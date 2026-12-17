# -*- coding: utf-8 -*-
"""
Forslag (proposals) til plan.json — blok 9 (9/9-2026).

Et forslag er en fil `data/proposals/<id>.json` med en liste af `changes`.
I denne blok findes kun `set_day`: dagens entries erstattes af forslagets
entries (eksisterende `done`-entries på datoen bevares altid).

Kontrakt (se blok9-spec §1):
  {id, createdAt, createdBy, title, note, summary[], status, decidedAt,
   result, changes[{date, action:'set_day', entries[{workout, libraryId?,
   templateId?, note?}]}]}
  status: pending | accepted | rejected | applied-offline

Anvendelse går ALTID gennem edit_apply.apply_edit(action='apply_proposal')
— både live (apply_edit.py via plan-edit.yml) og offline (`python3 -m
modules.proposals apply-offline <id>` fra scripts/). Ingen særvej: samme
simulation, samme Friel-gate, samme bike_library.check_week().

Ren logik uden netværk. Fil-I/O kun i load/save/list og i CLI'en.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from . import bike_library
from . import programs as _programs

ROOT = Path(__file__).resolve().parent.parent.parent
PROPOSALS_DIR = ROOT / "data" / "proposals"
STATUSES = ("pending", "accepted", "rejected", "applied-offline")
# 17/12-2026: set_race — felter der maa rettes paa et loeb. Dato og navn er
# noeglen og kan ikke saettes herfra; distance og type hoerer til loebet selv.
RACE_FIELDS = {"priority", "note", "registered", "registeredDate",
               "registrationOpens", "registrationUrl", "dateApprox"}

# 27/10-2026: set_goals — kropsmål pr. program (læses af update_kpi via GOALS).
# Kun disse nøgler, med et fornuftigt interval, så en tastefejl ikke slår igennem.
GOAL_RANGES = {"weightKg": (40, 150), "bodyFatPct": (3, 50)}
# 27/11-2026: set_week_targets kan nu ogsaa saette ugemetadata (lejre, sted,
# formaal). Tidligere kunne kun ctlTarget/tssTarget aendres via forslag, saa en
# flyttet traeningslejr skulle rettes i haanden i plan.json — det driftede.
WEEK_META_STR = ("blockType", "location", "note", "purpose", "keySession", "phase")
# QA 28/11-2026 (fund 1): phase kunne ikke saettes via et forslag, saa en
# faseomlaegning efter Friels tabel 6.5 ville kraeve haandredigering af
# plan.json — som CLAUDE.md forbyder. Hvidliste som for blockType, saa en
# tastefejl ikke slaar fasereglerne stille fra (fund 2).
PHASE_NAMES = ("Preparation", "Early Base", "Late Base", "Build", "Build 1", "Build 2",
               "Peak", "Peak 1", "Peak 2", "Race", "Race 1", "Race 2", "Transition",
               # de gamle navne, saa et forslag kan rulle tilbage
               "TRANSITION", "BASE", "BUILD", "STELVIO", "SPECIFIK", "TAPER")
# QA 27/11-2026 (fund 2): blockType var fri tekst, saa en tastefejl som
# "RECOVERYY" gik igennem og slog fasereglerne stille af for den uge
# (vo2_dose.week_target gav mal 15 i stedet for 0, friel._phase gav "").
BLOCK_TYPES = ("BASE", "BASE+", "BUILD", "BUILD+", "CAMP", "PEAK", "RACE",
               "RECOVERY", "REST", "SPECIFIK", "SPECIFIK+", "STELVIO", "TAPER")
WEEK_META_FIELDS = WEEK_META_STR + ("quota",)
QUOTA_KEYS = ("haard", "moderat")
# 27/11-2026: set_travel — rejse-ophold i plan["travel"]. Laeses af friel.py
# (camp-uger faar TSB-gulv -35), adaptation.py og plan_tab.py.
TRAVEL_STR = ("label", "label_home", "label_during")
TRAVEL_DATES = ("start", "end", "travel_home_date")
# 27/10-2026: set_weight_plan — programmets glidesti (modules/body.py). Tal med
# interval, datoer som ISO, holdFromMonth som YYYY-MM, note som tekst.
WEIGHT_PLAN_RANGES = {"startKg": (40, 150), "targetKg": (40, 150),
                      "bodyFatPctStart": (3, 50), "bodyFatPctTarget": (3, 50),
                      "maxLossPerWeekKg": (0.05, 1.0)}
WEIGHT_PLAN_DATES = ("cutStartsFrom", "targetDate")


def _validate_weight_plan(wp: dict) -> None:
    if not isinstance(wp, dict) or not wp:
        raise ValueError("set_weight_plan: weightPlan skal være et ikke-tomt objekt")
    for k, v in wp.items():
        if k in WEIGHT_PLAN_RANGES:
            lo, hi = WEIGHT_PLAN_RANGES[k]
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
                raise ValueError(f"set_weight_plan: {k}={v!r} ligger uden for {lo}-{hi}")
        elif k in WEIGHT_PLAN_DATES:
            try:
                date.fromisoformat(str(v))
            except ValueError:
                raise ValueError(f"set_weight_plan: {k}={v!r} er ikke en ISO-dato")
        elif k == "holdFromMonth":
            try:
                datetime.strptime(str(v), "%Y-%m")
            except ValueError:
                raise ValueError(f"set_weight_plan: holdFromMonth={v!r} skal være YYYY-MM")
        elif k == "note":
            if not isinstance(v, str):
                raise ValueError("set_weight_plan: note skal være tekst")
        else:
            raise ValueError(f"set_weight_plan: ukendt felt {k!r}")
    if "cutStartsFrom" in wp and "targetDate" in wp \
            and date.fromisoformat(wp["targetDate"]) <= date.fromisoformat(wp["cutStartsFrom"]):
        raise ValueError("set_weight_plan: targetDate skal ligge efter cutStartsFrom")
ENTRY_ID_PREFIX = "proposal:"


# -- fil-I/O ------------------------------------------------------------------

def proposal_path(pid: str, root: Optional[Path] = None) -> Path:
    if not pid or "/" in pid or "\\" in pid or pid.startswith("."):
        raise ValueError(f"Ugyldigt forslag-id {pid!r}")
    return (root or PROPOSALS_DIR) / f"{pid}.json"


def load(pid: str, root: Optional[Path] = None) -> dict:
    p = proposal_path(pid, root)
    if not p.exists():
        raise ValueError(f"Forslag {pid!r} findes ikke ({p.name})")
    prop = json.loads(p.read_text(encoding="utf-8"))
    validate(prop)
    return prop


def save(prop: dict, root: Optional[Path] = None) -> Path:
    validate(prop)
    p = proposal_path(prop["id"], root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(dumps(prop), encoding="utf-8")
    return p


def dumps(prop: dict) -> str:
    return json.dumps(prop, ensure_ascii=False, indent=2) + "\n"


def list_all(root: Optional[Path] = None) -> list[dict]:
    d = root or PROPOSALS_DIR
    if not d.exists():
        return []
    out = []
    for p in sorted(d.glob("*.json")):
        try:
            prop = json.loads(p.read_text(encoding="utf-8"))
            validate(prop)
        except Exception:
            continue                       # defekt fil må ikke vælte pipelinen
        out.append(prop)
    return out


def list_pending(root: Optional[Path] = None) -> list[dict]:
    return [p for p in list_all(root) if p.get("status") == "pending"]


def pid_from_entry_id(entry_id: str) -> str:
    """'proposal:<id>' -> '<id>'."""
    raw = entry_id or ""
    if not raw.startswith(ENTRY_ID_PREFIX) or len(raw) <= len(ENTRY_ID_PREFIX):
        raise ValueError(f"apply/reject_proposal kræver entryId 'proposal:<id>' (fik {entry_id!r})")
    return raw[len(ENTRY_ID_PREFIX):]


# -- validering ---------------------------------------------------------------

def validate(prop: dict) -> None:
    if not isinstance(prop, dict):
        raise ValueError("Forslag skal være et objekt")
    for k in ("id", "title", "status", "changes"):
        if k not in prop:
            raise ValueError(f"Forslag mangler feltet {k!r}")
    if prop["status"] not in STATUSES:
        raise ValueError(f"Ukendt status {prop['status']!r} (tilladt: {', '.join(STATUSES)})")
    if not isinstance(prop["changes"], list):
        raise ValueError("changes skal være en liste")
    seen = set()
    seen_tgt = set()
    seen_goals = set()
    seen_wp = set()
    seen_season = set()
    for ch in prop["changes"]:
        if ch.get("action") == "set_weight_plan":
            pid_ = ch.get("programId")
            if not isinstance(pid_, str) or not pid_:
                raise ValueError("set_weight_plan: programId mangler")
            if pid_ in seen_wp:
                raise ValueError(f"set_weight_plan: program {pid_} optræder to gange")
            seen_wp.add(pid_)
            _validate_weight_plan(ch.get("weightPlan"))
            continue
        if ch.get("action") == "set_zones":
            if not ch.get("ftpW") and not ch.get("thresholdSec"):
                raise ValueError("set_zones: ftpW og/eller thresholdSec mangler")
            if ch.get("ftpW") is not None and not 100 <= int(ch["ftpW"]) <= 500:
                raise ValueError(f"set_zones: ftpW {ch['ftpW']} uden for 100-500 W")
            continue
        if ch.get("action") == "set_race":
            if not isinstance(ch.get("programId"), str) or not ch["programId"]:
                raise ValueError("set_race: programId mangler")
            if not isinstance(ch.get("date"), str) or len(ch.get("date") or "") != 10:
                raise ValueError("set_race: date skal vaere YYYY-MM-DD")
            if not isinstance(ch.get("race"), dict) or not ch["race"]:
                raise ValueError("set_race: race skal vaere et ikke-tomt objekt")
            for k in ch["race"]:
                if k not in RACE_FIELDS:
                    raise ValueError(f"set_race: ukendt felt {k!r} (tilladt: {', '.join(sorted(RACE_FIELDS))})")
            continue
        if ch.get("action") == "set_goals":
            pid_, goals = ch.get("programId"), ch.get("goals")
            if not isinstance(pid_, str) or not pid_:
                raise ValueError("set_goals: programId mangler")
            if pid_ in seen_goals:
                raise ValueError(f"set_goals: program {pid_} optræder to gange")
            seen_goals.add(pid_)
            if not isinstance(goals, dict) or not goals:
                raise ValueError("set_goals: goals skal være et ikke-tomt objekt")
            for k, v in goals.items():
                if k not in GOAL_RANGES:
                    raise ValueError(f"set_goals: ukendt mål {k!r} (tilladt: {', '.join(GOAL_RANGES)})")
                lo, hi = GOAL_RANGES[k]
                if not isinstance(v, (int, float)) or isinstance(v, bool) or not lo <= v <= hi:
                    raise ValueError(f"set_goals: {k}={v!r} ligger uden for {lo}-{hi}")
            continue
        if ch.get("action") == "set_week_targets":
            # 14/9-2026: CTL-rekalibrering — ændrer ctlTarget/tssTarget på en programuge.
            pid_, wk = ch.get("programId"), ch.get("week")
            if not isinstance(pid_, str) or not pid_:
                raise ValueError("set_week_targets: programId mangler")
            if not isinstance(wk, int) or isinstance(wk, bool) or wk < 1:
                raise ValueError(f"set_week_targets: ugyldig week {wk!r}")
            if (pid_, wk) in seen_tgt:
                raise ValueError(f"set_week_targets: uge {wk} i {pid_} optræder to gange")
            seen_tgt.add((pid_, wk))
            has_num = any(isinstance(ch.get(k), (int, float)) and not isinstance(ch.get(k), bool)
                          for k in ("ctlTarget", "tssTarget"))
            has_meta = any(k in ch for k in WEEK_META_FIELDS)
            if not has_num and not has_meta:
                raise ValueError(
                    f"set_week_targets uge {wk}: ctlTarget, tssTarget eller mindst et "
                    f"metafelt ({', '.join(WEEK_META_FIELDS)}) skal angives")
            _validate_week_meta(ch, wk)
            continue
        if ch.get("action") == "set_travel":
            # 27/11-2026: rejse-ophold. Ingen datoer at synke (kun labels/gates).
            _validate_travel(ch)
            continue
        if ch.get("action") == "set_season":
            # 28/11-2026: faseliste og saesonmaal (ctlPeak, ftp/wkg). Hverken
            # programs[pid].phases eller season2027 kunne naas af de oevrige
            # actions, saa FTP-glidestien og CTL-maalet kunne kun rettes i
            # haanden — som CLAUDE.md forbyder.
            # QA 28/11: set_goals, set_weight_plan og set_week_targets havde
            # alle en dubletvagt. set_season havde ingen, saa to changes paa
            # samme program lod den sidste vinde i tavshed — og kortet
            # reklamerede for et loeb der ikke fandtes bagefter.
            if ch.get("programId") in seen_season:
                raise ValueError(f"set_season: program {ch.get('programId')} "
                                 f"optræder to gange")
            seen_season.add(ch.get("programId"))
            _validate_season(ch)
            continue
        if ch.get("action") == "set_actuals":
            # 27/11-2026: hvor langt planen er gennemfoert. Feltet laa fast paa
            # medoc-2026 (uge 8), saa INGEN uge i tds-2027 blev regnet som
            # historisk, og flag fra september stod stadig som aktuelle.
            _validate_actuals(ch)
            continue
        if ch.get("action") != "set_day":
            raise ValueError(f"Ukendt change-action {ch.get('action')!r} — kun set_day, set_week_targets, set_travel, set_actuals, set_season, set_goals, set_weight_plan, set_race og set_zones understøttes")
        try:
            d_iso = date.fromisoformat(str(ch.get("date"))).isoformat()
        except (TypeError, ValueError):
            raise ValueError(f"Ugyldig dato i change: {ch.get('date')!r}")
        if d_iso in seen:
            raise ValueError(f"Datoen {d_iso} optræder to gange i changes")
        seen.add(d_iso)
        if not isinstance(ch.get("entries"), list):
            raise ValueError(f"set_day {d_iso}: entries skal være en liste")
        if "time" in ch:
            _check_time(ch["time"], d_iso)
        for e in ch["entries"]:
            wo = e.get("workout")
            if wo is not None and not (isinstance(wo, dict) and wo.get("name") and wo.get("type")):
                raise ValueError(f"set_day {d_iso}: workout kræver name + type")


def _check_time(t, d_iso: str) -> None:
    """27/9-2026: set_day.time = starttid i kalenderen (samme format som
    athletes.<a>.timeOverrides): [h, m] for hele dagen, {"Ride": [h, m], ...}
    pr. disciplin, eller null for at fjerne dagens override."""
    def _hm(v):
        return (isinstance(v, list) and len(v) == 2
                and all(isinstance(x, int) and not isinstance(x, bool) for x in v)
                and 0 <= v[0] <= 23 and 0 <= v[1] <= 59)
    if t is None or _hm(t):
        return
    if isinstance(t, dict) and t and all(isinstance(k, str) and k and _hm(v) for k, v in t.items()):
        return
    raise ValueError(f"set_day {d_iso}: time skal være [h, m], {{disciplin: [h, m]}} eller null (fik {t!r})")


# -- id-generering ------------------------------------------------------------

def all_entry_ids(plan: dict) -> set:
    return {e.get("id")
            for a in (plan.get("athletes") or {}).values() if isinstance(a, dict)
            for d in a.get("days") or []
            for e in d.get("entries") or [] if e.get("id")}


def new_entry_id(d_iso: str, name: str, existing: set) -> str:
    """8 hex-tegn (samme form som planens øvrige id'er), deterministisk ud fra
    dato + navn, med tæller ved kollision."""
    n = 0
    while True:
        eid = hashlib.sha1(f"{d_iso}|{name}|{n}".encode("utf-8")).hexdigest()[:8]
        if eid not in existing:
            existing.add(eid)
            return eid
        n += 1


def _same_workout(a: dict, b: dict) -> bool:
    """Samme pas = samme libraryId, ellers samme navn+type. Bruges til at
    genbruge entry-id når et forslag kun ændrer note på et uændret pas."""
    if a.get("libraryId") or b.get("libraryId"):
        return a.get("libraryId") == b.get("libraryId")
    wa, wb = a.get("workout") or {}, b.get("workout") or {}
    return bool(wa) and wa.get("name") == wb.get("name") and wa.get("type") == wb.get("type")


# -- anvendelse (ren) ---------------------------------------------------------

def apply_changes(plan: dict, changes: list, athlete: str = "kennet") -> tuple[dict, list]:
    """Returnerer (ny_plan, datoer). Muterer IKKE input.

    set_day: dagens entries = [eksisterende done-entries] + forslagets entries.
    Id'er: et uændret pas (samme libraryId / navn+type) beholder sit id,
    ellers genereres et nyt 8-hex id der er unikt i hele planen."""
    sim = copy.deepcopy(plan)
    ath = sim["athletes"][athlete]
    days = {d["date"]: d for d in ath["days"]}
    existing_ids = all_entry_ids(sim)
    dates = []
    for ch in changes:
        if ch.get("action") == "set_week_targets":
            _apply_week_targets(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        if ch.get("action") == "set_travel":
            _apply_travel(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        if ch.get("action") == "set_actuals":
            _apply_actuals(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        if ch.get("action") == "set_season":
            _apply_season(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        if ch.get("action") == "set_zones":
            _apply_zones(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        if ch.get("action") == "set_race":
            _apply_race(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        if ch.get("action") == "set_goals":
            _apply_goals(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        if ch.get("action") == "set_weight_plan":
            _apply_weight_plan(sim, ch)
            continue                     # ingen dage berørt -> intet at synke
        d_iso = date.fromisoformat(str(ch["date"])).isoformat()
        day = days.get(d_iso)
        if day is None:
            day = {"date": d_iso, "entries": []}
            ath["days"].append(day)
            days[d_iso] = day
        old_entries = list(day.get("entries") or [])
        kept = [e for e in old_entries if e.get("done")]
        reusable = [e for e in old_entries if not e.get("done")]
        new_entries = []
        for spec in ch.get("entries") or []:
            e = {k: copy.deepcopy(v) for k, v in spec.items() if k != "id"}
            e.setdefault("workout", None)
            match = next((o for o in reusable if _same_workout(o, e)), None)
            if match is not None:
                reusable.remove(match)
                e = {"id": match["id"], **e}
            else:
                name = (e.get("workout") or {}).get("name") or "fri"
                e = {"id": new_entry_id(d_iso, name, existing_ids), **e}
            new_entries.append(e)
        day["entries"] = kept + new_entries
        if "time" in ch:
            # 27/9-2026: starttid -> timeOverrides (læses af Outlook/Intervals-synk)
            tov = ath.setdefault("timeOverrides", {})
            if ch["time"] is None:
                tov.pop(d_iso, None)
            else:
                tov[d_iso] = copy.deepcopy(ch["time"])
        dates.append(d_iso)
    ath["days"].sort(key=lambda d: d["date"])
    return sim, dates


def _validate_week_meta(ch: dict, wk: int) -> None:
    """Typetjek af ugemetadata i set_week_targets (27/11-2026)."""
    for k in WEEK_META_STR:
        if k not in ch:
            continue
        v = ch[k]
        if v is None:
            continue                     # None = fjern feltet
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"set_week_targets uge {wk}: {k} skal være en ikke-tom tekst")
    bt = ch.get("blockType")
    if isinstance(bt, str) and bt.strip().upper() not in BLOCK_TYPES:
        raise ValueError(f"set_week_targets uge {wk}: ukendt blockType {bt!r} "
                         f"(tilladt: {', '.join(BLOCK_TYPES)})")
    ph = ch.get("phase")
    if isinstance(ph, str) and ph.strip() not in PHASE_NAMES:
        raise ValueError(f"set_week_targets uge {wk}: ukendt phase {ph!r} "
                         f"(tilladt: {', '.join(PHASE_NAMES)})")
    if "quota" in ch and ch["quota"] is not None:
        q = ch["quota"]
        if not isinstance(q, dict) or not q:
            raise ValueError(f"set_week_targets uge {wk}: quota skal være et ikke-tomt objekt")
        # Lofterne kommer fra bike_library.meta.rules — IKKE et frit 0-7-interval.
        # Ellers kunne et forslag skrive quota.haard: 5 og dermed bryde den
        # ufravigelige regel ad en vej bike_library.check_week() ikke ser.
        try:
            rules = bike_library.meta().get("rules") or {}
        except Exception:
            rules = {}
        lofter = {"haard": rules.get("maxHaardPerWeek", 2),
                  "moderat": rules.get("maxModeratPerWeek", 2)}
        for qk, qv in q.items():
            if qk not in QUOTA_KEYS:
                raise ValueError(f"set_week_targets uge {wk}: ukendt quota-nøgle {qk!r} "
                                 f"(tilladt: {', '.join(QUOTA_KEYS)})")
            loft = lofter[qk]
            if not isinstance(qv, int) or isinstance(qv, bool) or not 0 <= qv <= loft:
                raise ValueError(f"set_week_targets uge {wk}: quota.{qk}={qv!r} skal være "
                                 f"0-{loft} (bike_library.meta.rules)")
    if "mirrorSeason" in ch and not isinstance(ch["mirrorSeason"], bool):
        raise ValueError(f"set_week_targets uge {wk}: mirrorSeason skal være true/false")
    if "mirrorNumbers" in ch and not isinstance(ch["mirrorNumbers"], bool):
        raise ValueError(f"set_week_targets uge {wk}: mirrorNumbers skal være true/false")


def _validate_travel(ch: dict) -> None:
    """Typetjek af set_travel (27/11-2026)."""
    trips = ch.get("travel")
    if not isinstance(trips, list) or not trips:
        raise ValueError("set_travel: travel skal være en ikke-tom liste")
    mode = ch.get("mode", "upsert")
    if mode not in ("upsert", "replace"):
        raise ValueError(f"set_travel: ukendt mode {mode!r} (tilladt: upsert, replace)")
    labels = set()
    for t in trips:
        if not isinstance(t, dict):
            raise ValueError("set_travel: hvert ophold skal være et objekt")
        label = t.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ValueError("set_travel: label mangler på et ophold")
        if label in labels:
            raise ValueError(f"set_travel: label {label!r} optræder to gange")
        labels.add(label)
        for k in TRAVEL_STR:
            if k in t and t[k] is not None and not isinstance(t[k], str):
                raise ValueError(f"set_travel {label}: {k} skal være tekst")
        dates = {}
        for k in TRAVEL_DATES:
            if k not in t or t[k] is None:
                continue
            try:
                dates[k] = date.fromisoformat(str(t[k]))
            except (TypeError, ValueError):
                raise ValueError(f"set_travel {label}: ugyldig dato i {k}: {t[k]!r}")
        if "start" not in dates:
            # upsert må patche et kendt ophold (fx kun end); replace skal være komplet.
            # Om label'en findes, afgøres i _apply_travel, som kan se planen.
            if mode == "replace":
                raise ValueError(f"set_travel {label}: start mangler")
            if len(t) < 2:
                raise ValueError(f"set_travel {label}: angiv mindst ét felt ud over label")
        else:
            if "end" in dates and dates["end"] < dates["start"]:
                raise ValueError(f"set_travel {label}: end ligger før start")
            if "travel_home_date" in dates and dates["travel_home_date"] < dates["start"]:
                raise ValueError(f"set_travel {label}: travel_home_date ligger før start")
        unknown = set(t) - set(TRAVEL_STR) - set(TRAVEL_DATES) - {"name"}
        if unknown:
            raise ValueError(f"set_travel {label}: ukendte felter {sorted(unknown)}")


SEASON_NUM = ("ctlPeak", "ctlAtRace", "ftpStart", "ftpTarget",
              "hoursPerWeekAvg", "hoursPerWeekPeak")
SEASON_FLOAT = ("wkgStart", "wkgTarget")
PHASE_NUM = ("weekFrom", "weekTo", "ftpTarget")


def _validate_season(ch: dict) -> None:
    """Typetjek af set_season (28/11-2026).

    `phases` erstatter HELE listen — en delvis opdatering ville efterlade
    huller i uge-daekningen, og daekningen er netop det ftp_track.phase_for()
    slaar op i.
    """
    pid_ = ch.get("programId")
    if not isinstance(pid_, str) or not pid_:
        raise ValueError("set_season: programId mangler")
    if not any(k in ch for k in ("phases", "season", "races", "weightPlan")):
        raise ValueError("set_season: angiv phases, season, races eller weightPlan")
    loeb = ch.get("races")
    if loeb is not None:
        if not isinstance(loeb, list) or not loeb:
            raise ValueError("set_season: races skal være en ikke-tom liste")
        for r in loeb:
            if not isinstance(r, dict) or not r.get("name"):
                raise ValueError("set_season: hvert løb skal have et navn")
            # QA 28/11: str() omkring datoen lod et TAL slippe igennem
            # (date.fromisoformat("20270307") er gyldig fra Python 3.11), og
            # 20270307 landede raat i planen. Derefter krakkede
            # programs.next_race paa "<" mellem str og int, og plan.schema.json
            # afviste filen i CI-trin b. Datoen skal vaere en streng paa
            # YYYY-MM-DD, og den gemmes normaliseret.
            d_ = r.get("date")
            if not isinstance(d_, str):
                raise ValueError(f"set_season {r.get('name')!r}: dato skal være "
                                 f"en streng på formen YYYY-MM-DD, ikke {type(d_).__name__}")
            try:
                r["date"] = date.fromisoformat(d_).isoformat()
            except ValueError:
                raise ValueError(f"set_season {r.get('name')!r}: ugyldig dato {d_!r}")
            # QA 28/11: skemaets enum afviser null, koden tog det imod.
            # Udelad feltet i stedet for at skrive null i det.
            if "priority" in r and r["priority"] not in ("A", "B", "C"):
                raise ValueError(f"set_season {r['name']!r}: priority skal være "
                                 f"A, B eller C — udelad feltet hvis løbet ikke "
                                 f"har en prioritet")
    if "weightPlan" in ch:
        # QA 28/11: set_season.weightPlan havde kun et isinstance-tjek, mens
        # set_weight_plan havde rigtige graenser. {} tomte planen uden protest.
        if not isinstance(ch["weightPlan"], dict) or not ch["weightPlan"]:
            raise ValueError("set_season: weightPlan skal være et ikke-tomt objekt")
        _validate_weight_plan(ch["weightPlan"])
    for k, v in (ch.get("season") or {}).items():
        if k in SEASON_NUM:
            if not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0:
                raise ValueError(f"set_season: {k}={v!r} skal være et tal >= 0")
        elif k in SEASON_FLOAT:
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 < v < 10:
                raise ValueError(f"set_season: {k}={v!r} skal være W/kg mellem 0 og 10")
        else:
            raise ValueError(f"set_season: ukendt sæsonfelt {k!r} "
                             f"(tilladt: {', '.join(SEASON_NUM + SEASON_FLOAT)})")
    faser = ch.get("phases")
    if faser is None:
        return
    if not isinstance(faser, list) or not faser:
        raise ValueError("set_season: phases skal være en ikke-tom liste")
    sidste = 0
    for f in faser:
        if not isinstance(f, dict):
            raise ValueError("set_season: hver fase skal være et objekt")
        navn = f.get("name")
        if not isinstance(navn, str) or navn.strip() not in PHASE_NAMES:
            raise ValueError(f"set_season: ukendt fasenavn {navn!r} "
                             f"(tilladt: {', '.join(PHASE_NAMES)})")
        # QA 28/11: koden tog imod ftpTarget: 274.5, men skemaet kraever
        # integer — et forslag koden godkendte kunne ikke committes, og floaten
        # blev skrevet videre til ugerne uden afrunding.
        for k in PHASE_NUM:
            if k in f and (not isinstance(f[k], int) or isinstance(f[k], bool)):
                raise ValueError(f"set_season {navn}: {k} skal være et heltal")
        # Mangler ftpTarget eller wkgTarget, mister ugerne feltet. Det er i
        # orden, men det skal vaere et valg — en fase der kun saetter det ene
        # efterlader ugerne med halve maal.
        if ("ftpTarget" in f) != ("wkgTarget" in f):
            raise ValueError(f"set_season {navn}: angiv både ftpTarget og "
                             f"wkgTarget, eller ingen af dem")
        if "wkgTarget" in f and not (0 < f["wkgTarget"] < 10):
            raise ValueError(f"set_season {navn}: wkgTarget skal være mellem 0 og 10")
        lo, hi = f.get("weekFrom"), f.get("weekTo")
        if not isinstance(lo, int) or not isinstance(hi, int) or hi < lo:
            raise ValueError(f"set_season {navn}: weekFrom/weekTo mangler eller vender forkert")
        if lo != sidste + 1:
            raise ValueError(f"set_season {navn}: starter i uge {lo}, men forrige fase "
                             f"sluttede i uge {sidste} — faserne skal dække uden huller")
        sidste = hi
        ukendt = set(f) - set(PHASE_NUM) - {"name", "wkgTarget", "note"}
        if ukendt:
            raise ValueError(f"set_season {navn}: ukendte felter {sorted(ukendt)}")


def _apply_season(sim: dict, ch: dict) -> dict:
    """Skriver phases paa BAADE programmet og season2027, saa de to kopier ikke
    driver fra hinanden, plus saesonmaalene i season2027."""
    pid_ = ch["programId"]
    prog = (sim.get("programs") or {}).get(pid_)
    if not isinstance(prog, dict):
        raise ValueError(f"set_season: program {pid_!r} findes ikke i plan.programs")
    faser = ch.get("phases")
    if faser is not None:
        total = prog.get("totalWeeks") or 0
        if total and faser[-1]["weekTo"] != total:
            raise ValueError(f"set_season: sidste fase slutter i uge {faser[-1]['weekTo']}, "
                             f"men {pid_} har {total} uger")
        prog["phases"] = copy.deepcopy(faser)
        season = sim.setdefault("season2027", {})
        if season.get("targetRace") in (None, pid_):
            season["phases"] = copy.deepcopy(faser)
        # 28/11-2026: hver uge baerer ogsaa sit eget phase-navn, ftpTarget og
        # wkgTarget, men ingen handling kunne skrive dem. Alle 51 uger stod paa
        # det gamle system (278 -> 320) mens faserne var rekalibreret
        # (257 -> 295). De foelger nu fasen automatisk.
        #
        # QA 28/11 fandt tre fejl i foerste udgave af denne synk:
        #  1. den rettede kun programmets uger, ikke season2027.weeks, som
        #     baerer de SAMME felter — forslaget gjorde derfor
        #     test_tds_weeks_1_2_match_legacy_15_16 roed naar det blev anvendt.
        #  2. den flyttede tallene men ikke ugens "phase"-navn, saa en flyttet
        #     fasegraense gav ugen nyt tal og gammelt navn. Plan-fanen laeser
        #     navnet, FTP-kortet laeser faselisten — de ville sige hver sit.
        #  3. en fase uden ftpTarget efterlod ugerne paa de gamle tal, saa de
        #     viste 278 som fasemaal samtidig med at der ikke VAR et fasemaal.
        #     Mangler fasen feltet, fjernes det derfor fra ugen.
        _lister = [prog.get("weeks") or []]
        if season.get("targetRace") in (None, pid_):
            _lister.append(season.get("weeks") or [])
        for _uger in _lister:
            for w in _uger:
                if "week" not in w:
                    continue
                f = next((x for x in faser
                          if x["weekFrom"] <= w["week"] <= x["weekTo"]), None)
                if not f:
                    continue
                if "phase" in w and f.get("name"):
                    w["phase"] = f["name"]
                for k in ("ftpTarget", "wkgTarget"):
                    if k not in w:
                        continue
                    if k in f:
                        w[k] = f[k]
                    else:
                        del w[k]
    if ch.get("races") is not None:
        # Hel liste, som phases: en delvis opdatering ville efterlade et loeb
        # i den ene kopi og ikke i den anden.
        prog["races"] = copy.deepcopy(ch["races"])
        ns = sim.setdefault("nextSeason", {})
        if ns.get("races") is not None:
            # QA 28/11: foerste udgave kopierede HELE programlisten over, saa
            # CPH Half 2026-09-20 landede i 2027-saesonens liste. nextSeason
            # har sit eget aar; kun loeb i det aar hoerer der.
            aar = ns.get("year")
            ns["races"] = copy.deepcopy(
                [r for r in ch["races"]
                 if aar is None or str(r.get("date", ""))[:4] == str(aar)])
    if "weightPlan" in ch:
        # season2027's kopi laa paa gamle tal (72,2 -> 68 kg pr. 31/1) mens
        # programmets var rettet 22/11. Ingen laeser den i dag, men den dag
        # nogen goer, er tallet forkert.
        sim.setdefault("season2027", {})["weightPlan"] = copy.deepcopy(ch["weightPlan"])
    for k, v in (ch.get("season") or {}).items():
        sim.setdefault("season2027", {})[k] = v
    return prog.get("phases")


def _validate_actuals(ch: dict) -> None:
    """Typetjek af set_actuals (27/11-2026)."""
    pid_ = ch.get("programId")
    if not isinstance(pid_, str) or not pid_:
        raise ValueError("set_actuals: programId mangler")
    wk = ch.get("throughWeek")
    if not isinstance(wk, int) or isinstance(wk, bool) or wk < 0:
        raise ValueError(f"set_actuals: ugyldig throughWeek {wk!r} (0 = intet gennemført)")
    if ch.get("athlete") is not None and not isinstance(ch["athlete"], str):
        raise ValueError("set_actuals: athlete skal være en tekst")


def _apply_actuals(sim: dict, ch: dict) -> dict:
    """Saetter athletes.<a>.actualsThroughWeek + ...Program.

    Ugenummeret skal findes i programmet, ellers ville et tastefejl-tal gore
    hele planen historisk (og dermed alle flag grå).
    """
    pid_ = ch["programId"]
    prog = (sim.get("programs") or {}).get(pid_)
    if not isinstance(prog, dict):
        raise ValueError(f"set_actuals: program {pid_!r} findes ikke i plan.programs")
    wk = ch["throughWeek"]
    total = prog.get("totalWeeks") or 0
    if wk > total:
        raise ValueError(f"set_actuals: throughWeek {wk} er over {pid_}'s {total} uger")
    athlete = ch.get("athlete") or "kennet"
    ath = (sim.get("athletes") or {}).get(athlete)
    if not isinstance(ath, dict):
        raise ValueError(f"set_actuals: atlet {athlete!r} findes ikke")
    ath["actualsThroughWeek"] = wk
    ath["actualsThroughWeekProgram"] = pid_
    return ath


def _apply_week_targets(sim: dict, ch: dict) -> dict:
    """Muterer sim['programs'][programId]['weeks'][week] med ctlTarget/tssTarget
    og — fra 27/11-2026 — ugemetadata (blockType, location, note, purpose,
    keySession, quota). Metadata spejles i sim['season2027']['weeks'] for den
    uge der har samme ugenummer OG samme startdato, medmindre mirrorSeason er
    false; tal spejles ikke, fordi de to lister har hver sin CTL-kurve."""
    progs = sim.get("programs")
    prog = progs.get(ch["programId"]) if isinstance(progs, dict) else None
    if not isinstance(prog, dict):
        raise ValueError(f"set_week_targets: program {ch['programId']!r} findes ikke i plan.programs")
    wk = next((w for w in (prog.get("weeks") or []) if w.get("week") == ch["week"]), None)
    if wk is None:
        raise ValueError(f"set_week_targets: uge {ch['week']} findes ikke i {ch['programId']}")
    for k in ("ctlTarget", "tssTarget"):
        v = ch.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            wk[k] = int(round(v))
    meta = _week_meta_patch(ch)
    _patch_week_meta(wk, meta)
    # 28/11-2026: tal spejles KUN naar man beder om det. season2027.weeks baerer
    # en aeldre CTL-kurve, og de to afveg i 46 af 51 uger. Standarden er stadig
    # ikke at spejle, fordi de to lister historisk har haft hver sin kurve med
    # vilje — men nu kan de bringes i sync uden haandredigering.
    if ch.get("mirrorNumbers"):
        season = sim.get("season2027")
        twin = None
        if isinstance(season, dict):
            twin = next((w for w in (season.get("weeks") or [])
                         if w.get("week") == ch["week"] and w.get("start") == wk.get("start")), None)
        if twin is None:
            # QA 28/11: uden twin skete der INGENTING, uden fejl og uden
            # kortlinje — man troede tallene var i sync. De to lister har
            # historisk forskudte startdatoer, saa det er en reel risiko.
            raise ValueError(
                f"set_week_targets uge {ch['week']}: mirrorNumbers er sat, men "
                f"season2027 har ingen uge {ch['week']} der starter "
                f"{wk.get('start')} — intet at spejle")
        # QA 28/11: "if k in wk" laeste ugens NUVAERENDE vaerdi, saa et forslag
        # der kun naevnte tssTarget ogsaa overskrev twin'ens ctlTarget med
        # programmets. Spejl kun de noegler changen selv angiver.
        for k in ("ctlTarget", "tssTarget"):
            if isinstance(ch.get(k), (int, float)) and not isinstance(ch.get(k), bool):
                twin[k] = wk[k]
    if meta and ch.get("mirrorSeason", True):
        season = sim.get("season2027")
        if isinstance(season, dict):
            twin = next((w for w in (season.get("weeks") or [])
                         if w.get("week") == ch["week"] and w.get("start") == wk.get("start")), None)
            if twin is not None:
                _patch_week_meta(twin, meta)
    return wk


def _week_meta_patch(ch: dict) -> dict:
    """De metafelter forslaget faktisk nævner — None betyder 'fjern feltet'."""
    return {k: ch[k] for k in WEEK_META_FIELDS if k in ch}


def _patch_week_meta(wk: dict, meta: dict) -> None:
    for k, v in meta.items():
        if v is None:
            wk.pop(k, None)
        else:
            wk[k] = copy.deepcopy(v)


def _apply_travel(sim: dict, ch: dict) -> list:
    """Muterer sim['travel']. mode=upsert (standard) opdaterer ophold med samme
    label og tilføjer resten; mode=replace erstatter hele listen. Sorteres på
    startdato, så plan-fanen og friel-gaten læser dem i rækkefølge."""
    trips = [copy.deepcopy(t) for t in ch["travel"]]
    if ch.get("mode", "upsert") == "replace":
        sim["travel"] = sorted(trips, key=lambda t: t["start"])
        return sim["travel"]
    cur = sim.setdefault("travel", [])
    by_label = {t.get("label"): t for t in cur if isinstance(t, dict)}
    for t in trips:
        old_t = by_label.get(t["label"])
        if old_t is None:
            if not t.get("start"):
                raise ValueError(f"set_travel {t['label']}: start mangler for nyt ophold")
            cur.append(t)
        else:
            old_t.update(t)
            if old_t.get("end") and old_t["end"] < old_t["start"]:
                raise ValueError(f"set_travel {old_t['label']}: end ligger før start efter fletning")
    cur.sort(key=lambda t: t.get("start") or "")
    return cur


def _apply_goals(sim: dict, ch: dict) -> dict:
    """Muterer sim['programs'][programId]['goals'] med de angivne mål."""
    progs = sim.get("programs")
    prog = progs.get(ch["programId"]) if isinstance(progs, dict) else None
    if not isinstance(prog, dict):
        raise ValueError(f"set_goals: program {ch['programId']!r} findes ikke i plan.programs")
    goals = prog.setdefault("goals", {})
    for k, v in ch["goals"].items():
        goals[k] = v
    return goals


def _apply_zones(sim: dict, ch: dict) -> dict:
    """Saetter atletens zoner ud fra ftpW og/eller thresholdSec, praecis som
    edit_apply's set_zones-action. Tilfoejet 17/12-2026: zonerne blev kun skrevet,
    hvis Kennet selv huskede at dispatche set_zones efter en FTP-test, og en glemt
    test ville lade hele foraaret koere videre paa et gammelt tal. ftp_detect.py
    laver forslaget automatisk; mennesket godkender det.
    """
    from . import zones as _zones
    ath = ch.get("athlete", "kennet")
    cur = (sim.get("athletes", {}).get(ath) or {}).get("zones")
    if not cur:
        raise ValueError(f"set_zones: atlet {ath!r} har ingen zones-blok")
    sim["athletes"][ath]["zones"] = _zones.set_zones(
        cur, threshold_sec=ch.get("thresholdSec"), ftp_w=ch.get("ftpW"))
    if ch.get("ftpW"):
        from . import ftp_track
        eff = date.fromisoformat(ch["effectiveFrom"]) if ch.get("effectiveFrom") else date.today()
        ftp_track.record(sim, int(ch["ftpW"]), eff, ch.get("source") or "set_zones (forslag)", ath)
    return sim["athletes"][ath]["zones"]


def _apply_race(sim: dict, ch: dict) -> dict:
    """Opdaterer ET loeb i sim['programs'][programId]['races'], matchet paa dato.
    Tilfoejet 17/12-2026: TdS stod som registered=false med noten "Tjek 20/9",
    selv om Kennet tilmeldte sig 27/10. Der fandtes ingen vej til at rette et
    loebsfelt via forslag, og plan.json maa ikke rettes ved commit.
    Kun felterne i RACE_FIELDS kan saettes; dato og navn er noeglen, ikke data.
    """
    progs = sim.get("programs")
    prog = progs.get(ch["programId"]) if isinstance(progs, dict) else None
    if not isinstance(prog, dict):
        raise ValueError(f"set_race: program {ch['programId']!r} findes ikke i plan.programs")
    races = prog.get("races") or []
    hit = [r for r in races if r.get("date") == ch["date"]]
    if not hit:
        raise ValueError(f"set_race: intet loeb paa {ch['date']} i {ch['programId']}")
    if len(hit) > 1:
        raise ValueError(f"set_race: flere loeb paa {ch['date']} — kan ikke entydigt rettes")
    race = hit[0]
    for k, v in ch["race"].items():
        if v is None:
            race.pop(k, None)
        else:
            race[k] = v
    return race


def _apply_weight_plan(sim: dict, ch: dict) -> dict:
    """Fletter ch['weightPlan'] ind i sim['programs'][programId]['weightPlan'] og
    tjekker den samlede glidesti (targetDate efter cutStartsFrom)."""
    progs = sim.get("programs")
    prog = progs.get(ch["programId"]) if isinstance(progs, dict) else None
    if not isinstance(prog, dict):
        raise ValueError(f"set_weight_plan: program {ch['programId']!r} findes ikke i plan.programs")
    wp = prog.setdefault("weightPlan", {})
    for k, v in ch["weightPlan"].items():
        wp[k] = v
    if wp.get("cutStartsFrom") and wp.get("targetDate") \
            and date.fromisoformat(str(wp["targetDate"])) <= date.fromisoformat(str(wp["cutStartsFrom"])):
        raise ValueError("set_weight_plan: targetDate skal ligge efter cutStartsFrom")
    return wp


def target_changes_for_data(plan: dict, changes: list) -> list:
    """[{programId, week, isoWeek, start, ctlBefore, ctlAfter, tssBefore, tssAfter}]
    for hver set_week_targets — til forslagskortet."""
    out = []
    for ch in changes:
        if ch.get("action") != "set_week_targets":
            continue
        prog = (plan.get("programs") or {}).get(ch["programId"]) or {}
        wk = next((w for w in (prog.get("weeks") or []) if w.get("week") == ch["week"]), {})
        start = wk.get("start")
        out.append({
            "programId": ch["programId"], "week": ch["week"],
            "isoWeek": date.fromisoformat(start).isocalendar()[1] if start else None,
            "start": start, "blockType": wk.get("blockType"),
            "ctlBefore": wk.get("ctlTarget"), "ctlAfter": ch.get("ctlTarget", wk.get("ctlTarget")),
            "tssBefore": wk.get("tssTarget"), "tssAfter": ch.get("tssTarget", wk.get("tssTarget")),
            "metaAfter": {k: v for k, v in _week_meta_patch(ch).items() if v is not None} or None,
        })
    return out


# -- kælderkvoter pr. berørt uge ----------------------------------------------

def _week_key(plan: dict, d_iso: str, athlete: str):
    prog = _programs.active_program(plan, athlete, today=d_iso)
    if not prog:
        return None
    w = _programs.week_no_raw(prog, d_iso)
    return (prog.get("id") or prog.get("name"), w, _programs.week_start(prog, w).isoformat())


def week_library_ids(plan: dict, athlete: str, week_start_iso: str) -> list:
    """libraryId'er (kun kendte kælderpas) i ugen der starter mandag `week_start_iso`."""
    start = date.fromisoformat(week_start_iso)
    known = set(bike_library.ids())
    out = []
    for d in plan["athletes"][athlete]["days"]:
        dd = date.fromisoformat(d["date"])
        if 0 <= (dd - start).days < 7:
            for e in d.get("entries") or []:
                lid = e.get("libraryId")
                if lid in known and e.get("workout"):
                    out.append(lid)
    return out


def week_cycling_loads(plan: dict, athlete: str, week_start_iso: str) -> list:
    """(etiket, load) for ALLE cykelpas i ugen — ogsaa udendoers uden libraryId.
    Kendt kaelderpas -> bike_library.load_of. Ellers friel.entry_load, der
    klassificerer paa pasnavn. Tilfoejet 17/12-2026, fordi week_library_ids()
    kun saa kaelderpas og dermed lod lejrugernes haarde pas passere kvoten.
    """
    from . import friel as _friel
    start = date.fromisoformat(week_start_iso)
    known = set(bike_library.ids())
    prog = _programs.active_program(plan) or {}
    race_dates = {r.get("date") for r in (prog.get("races") or []) if r.get("date")}
    out = []
    for d in plan["athletes"][athlete]["days"]:
        dd = date.fromisoformat(d["date"])
        if not (0 <= (dd - start).days < 7):
            continue
        for e in d.get("entries") or []:
            wo = e.get("workout")
            if not wo:
                continue
            lid = e.get("libraryId")
            if lid in known:
                out.append((lid, bike_library.load_of(lid)))
                continue
            if (wo.get("type") or "") not in ("Ride", "VirtualRide", "GravelRide",
                                              "MountainBike", "Gravel"):
                continue
            # Selve loebet er ugens haarde pas, ikke et moderat traeningspas.
            # Uden dette blev Stelvio klassificeret moderat og sprang uge 39's
            # kvote (haard 1, moderat 0).
            if d["date"] in race_dates:
                out.append((wo.get("name") or "loeb", "haard"))
                continue
            ld = _friel.entry_load(e)
            if ld:
                out.append((wo.get("name") or "udendoers tur", ld))
    return out


def check_weeks(plan: dict, dates: list, athlete: str = "kennet") -> list:
    """bike_library.check_week() for hver programuge de ændrede datoer rammer.
    Returnerer [(ugelabel, [advarsler])] — kun uger med brud."""
    weeks = {}
    for d_iso in dates:
        k = _week_key(plan, d_iso, athlete)
        if k:
            weeks[k] = True
    out = []
    for (_pid, w, ws) in sorted(weeks, key=lambda k: k[2]):
        warn = bike_library.check_week_pairs(week_cycling_loads(plan, athlete, ws))
        if warn:
            out.append((f"uge {w} ({ws})", warn))
    return out


def week_load_counts(plan: dict, athlete: str, week_start_iso: str) -> dict:
    """{haard, moderat, let} for ugen — til rapport/kvote-sammenligning."""
    counts = {"haard": 0, "moderat": 0, "let": 0}
    for lid in week_library_ids(plan, athlete, week_start_iso):
        counts[bike_library.load_of(lid)] = counts.get(bike_library.load_of(lid), 0) + 1
    return counts


# -- data.json-visning --------------------------------------------------------

def _names(entries) -> list:
    out = []
    for e in entries or []:
        wo = e.get("workout")
        if wo and wo.get("name"):
            out.append(wo["name"] + (" (valgfri)" if e.get("optional") else ""))
    return out


def _season_lines(plan: dict, changes: list) -> list:
    """Linjer til forslagskortet for de aendringer der IKKE rammer en dag eller
    et ugemaal. 28/11-2026: et set_season-forslag kunne tilfoeje et loeb og
    omskrive 51 ugers FTP-maal uden at kortet viste andet end ugemaalet, saa
    Kennet ville godkende i blinde.

    Kortet maa hverken tie om noget eller paastaa noget. QA 28/11 fandt begge:
    en aendret dato eller prioritet paa et loeb gav INGEN linje (A-loebet kunne
    flyttes et aar og nedgraderes i tavshed), og vaegtplan-linjen var haardkodet
    til "bringes i sync med programmets" uanset hvad der faktisk skete.

    Taaler ugyldige data: pipelinen kalder summarize_for_data UDEN at kalde
    validate() foerst, saa et haandskrevet forslag med fx races som liste af
    strenge naaede hertil og kastede AttributeError. Forslaget forsvandt saa
    lydloest fra kortet.
    """
    ud = []

    def _loeb_noegle(r):
        if not isinstance(r, dict):
            return (str(r), None, None)
        return (r.get("name"), r.get("date"), r.get("priority"))

    def _loeb_tekst(r):
        if not isinstance(r, dict):
            return str(r)
        pri = r.get("priority")
        return f"{r.get('name')} {r.get('date')}" + (f" ({pri}-løb)" if pri else "")

    for ch in changes:
        if ch.get("action") != "set_season":
            continue
        pid_ = ch.get("programId")
        prog = (plan.get("programs") or {}).get(pid_) or {}

        loeb = ch.get("races")
        if isinstance(loeb, list):
            foer = {_loeb_noegle(r) for r in (prog.get("races") or [])}
            foer_navne = {k[0] for k in foer}
            efter = {_loeb_noegle(r) for r in loeb}
            for r in loeb:
                n = _loeb_noegle(r)
                if n in foer:
                    continue
                if n[0] in foer_navne:
                    # Samme loeb, aendret dato eller prioritet.
                    gl = next(k for k in foer if k[0] == n[0])
                    dele = []
                    if gl[1] != n[1]:
                        dele.append(f"dato {gl[1]} → {n[1]}")
                    if gl[2] != n[2]:
                        dele.append(f"prioritet {gl[2] or '—'} → {n[2] or '—'}")
                    ud.append(f"{n[0]}: " + ", ".join(dele))
                else:
                    ud.append("Nyt løb: " + _loeb_tekst(r))
            for navn in sorted(k[0] for k in foer if k[0] not in {x[0] for x in efter}):
                ud.append(f"Løb fjernet: {navn}")

        faser = ch.get("phases")
        if isinstance(faser, list):
            n_ftp = n_wkg = n_navn = 0
            for w in (prog.get("weeks") or []):
                if "week" not in w:
                    continue
                f = next((x for x in faser
                          if x.get("weekFrom", 0) <= w["week"] <= x.get("weekTo", 0)), None)
                if not f:
                    continue
                if "phase" in w and f.get("name") and w["phase"] != f["name"]:
                    n_navn += 1
                if "ftpTarget" in w and w.get("ftpTarget") != f.get("ftpTarget"):
                    n_ftp += 1
                if "wkgTarget" in w and w.get("wkgTarget") != f.get("wkgTarget"):
                    n_wkg += 1
            if n_ftp or n_wkg:
                hvad = " og ".join([x for x in (("FTP-mål" if n_ftp else ""),
                                                ("W/kg-mål" if n_wkg else "")) if x])
                ud.append(f"{max(n_ftp, n_wkg)} ugers {hvad} rettes til at følge "
                          f"fasen de ligger i")
            if n_navn:
                ud.append(f"{n_navn} uger får nyt fasenavn")
            navne = [x.get("name") if isinstance(x, dict) else str(x) for x in faser]
            if navne != [x.get("name") for x in (prog.get("phases") or [])]:
                ud.append("Faseinddelingen ændres: " + ", ".join(str(x) for x in navne))

        if "weightPlan" in ch:
            ny_wp = ch["weightPlan"] if isinstance(ch["weightPlan"], dict) else {}
            gl_wp = ((plan.get("season2027") or {}).get("weightPlan") or {})
            if gl_wp != ny_wp:
                if ny_wp and ny_wp == (prog.get("weightPlan") or {}):
                    ud.append("Vægtplanen i season2027 bringes i sync med programmets")
                else:
                    ud.append("Vægtplanen i season2027 ændres")

        for k, v in (ch.get("season") or {}).items():
            gl = (plan.get("season2027") or {}).get(k)
            if gl != v:
                ud.append(f"Sæsonmål {k}: {gl} → {v}")

    # QA 28/11: linjerne lagdes oven paa prop["summary"], saa en forfatter der
    # selv skrev "Nyt loeb: ..." fik den to gange.
    set_ = []
    for x in ud:
        if x not in set_:
            set_.append(x)
    return set_


def _flet_summary(forfatter: list, udledt: list) -> list:
    ud = list(forfatter)
    for x in udledt:
        if x not in ud:
            ud.append(x)
    return ud


def summarize_for_data(plan: dict, prop: dict, athlete: str = "kennet") -> dict:
    """Ét element til data.json's `proposals`: before = nuværende plan,
    after = forslaget, grupperet pr. ISO-uge (mandag start)."""
    days = {d["date"]: d for d in plan["athletes"][athlete]["days"]}
    sim, dates = apply_changes(plan, prop["changes"], athlete)
    sim_days = {d["date"]: d for d in sim["athletes"][athlete]["days"]}
    weeks = {}
    for d_iso in sorted(dates):
        dd = date.fromisoformat(d_iso)
        iso_week = dd.isocalendar()[1]
        start = date.fromordinal(dd.toordinal() - dd.weekday()).isoformat()
        wk = weeks.setdefault(start, {"isoWeek": iso_week, "start": start, "days": []})
        wk["days"].append({
            "date": d_iso,
            "before": _names((days.get(d_iso) or {}).get("entries")),
            "after": _names((sim_days.get(d_iso) or {}).get("entries")),
        })
    return {
        "id": prop["id"],
        "title": prop.get("title", ""),
        "createdAt": prop.get("createdAt"),
        "status": prop.get("status"),
        "summary": _flet_summary(list(prop.get("summary") or []),
                                 _season_lines(plan, prop["changes"])),
        "note": prop.get("note") or "",
        "weeks": [weeks[k] for k in sorted(weeks)],
        "targets": target_changes_for_data(plan, prop["changes"]),
    }


def build_data_proposals(plan: dict, root: Optional[Path] = None,
                         athlete: str = "kennet") -> list:
    """data.json['proposals'] — alle pending forslag; tomt array når ingen."""
    out = []
    for prop in list_pending(root):
        try:
            out.append(summarize_for_data(plan, prop, athlete))
        except Exception as e:                       # ét defekt forslag må ikke vælte resten
            print(f"  forslag {prop.get('id')}: kunne ikke opsummeres ({e})")
    return out


# -- beslutning ---------------------------------------------------------------

def decide(prop: dict, status: str, result: Optional[dict] = None,
           now: Optional[datetime] = None) -> dict:
    """Sætter status/decidedAt/result (kopi)."""
    if status not in STATUSES or status == "pending":
        raise ValueError(f"Ugyldig beslutning {status!r}")
    out = dict(prop)
    out["status"] = status
    out["decidedAt"] = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    out["result"] = result
    return out


# -- offline anvendelse (samme kode som live) ---------------------------------

def apply_offline(pid: str, plan_path: Optional[Path] = None,
                  root: Optional[Path] = None, confirmed_warn: bool = False,
                  write: bool = True) -> dict:
    """Anvender forslaget på data/plan.json gennem edit_apply.apply_edit
    (action 'apply_proposal') — NØJAGTIG samme vej som plan-edit.yml, blot
    uden Intervals/Outlook/GitHub. Sætter status 'applied-offline'."""
    from . import edit_apply
    plan_path = plan_path or (ROOT / "data" / "plan.json")
    prop = load(pid, root)
    plan_raw = plan_path.read_text(encoding="utf-8")
    res = edit_apply.apply_edit(plan_raw, "apply_proposal", ENTRY_ID_PREFIX + pid,
                                {"proposal": prop}, confirmed_warn=confirmed_warn)
    if res["status"] != "ok":
        return res
    if write:
        plan_path.write_text(res["new_plan_raw"], encoding="utf-8")
        save(decide(prop, "applied-offline",
                    {"dates_changed": res["dates_changed"], "commit": None}), root)
    return res


def _cli(argv):
    import sys
    if len(argv) >= 2 and argv[0] == "apply-offline":
        res = apply_offline(argv[1], confirmed_warn="--confirm-warn" in argv,
                            write="--dry-run" not in argv)
        print(f"{res['status']}: {res['gate']['msg']}")
        print(f"datoer: {len(res['dates_changed'])} — {', '.join(res['dates_changed'])}")
        return 0 if res["status"] == "ok" else 1
    print("brug: python3 -m modules.proposals apply-offline <id> [--confirm-warn] [--dry-run]",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    import sys
    sys.exit(_cli(sys.argv[1:]))
