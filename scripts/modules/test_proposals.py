# -*- coding: utf-8 -*-
"""Tests for proposals + edit_apply apply_proposal/reject_proposal (blok 9).

Kør: python3 -m pytest scripts/modules/test_proposals.py -q
"""
import copy
import json
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from datetime import date
from modules import bike_library, edit_apply, proposals

ROOT = Path(__file__).resolve().parent.parent.parent
PLAN = json.loads((ROOT / "data" / "plan.json").read_text(encoding="utf-8"))
REAL_PROPOSAL = ROOT / "data" / "proposals" / "2026-09-07-uge3-8.json"


def _plan():
    return copy.deepcopy(PLAN)


def _day(plan, d_iso, athlete="kennet"):
    return next((d for d in plan["athletes"][athlete]["days"] if d["date"] == d_iso), None)


def _future_free_dates(plan, n=2, after="2026-10-25"):
    """Fremtidige datoer uden done-entries (planen slutter 1/11-2026 -> uge 8)."""
    out = []
    for d in plan["athletes"]["kennet"]["days"]:
        if d["date"] > after and not any(e.get("done") for e in d["entries"]):
            out.append(d["date"])
        if len(out) >= n:
            break
    assert len(out) >= n
    return out


def _styrke(tid="styrke-fs4-a-2r", note="test"):
    t = edit_apply._find_template(tid)
    return {"workout": {"name": t["name"], "type": t["type"],
                        "moving_time": t["moving_time"], "description": t["description"]},
            "templateId": tid, "note": note}


def _prop(changes, pid="t-1", status="pending"):
    return {"id": pid, "createdAt": "2026-09-09T10:00:00Z", "createdBy": "test",
            "title": "Test", "note": "n", "summary": ["s"], "status": status,
            "decidedAt": None, "result": None, "changes": changes}


# -- apply_changes (ren) -------------------------------------------------------

def test_set_day_replaces_entries_and_generates_unique_ids():
    plan = _plan()
    d1, d2 = _future_free_dates(plan)
    sim, dates = proposals.apply_changes(plan, [
        {"date": d1, "action": "set_day", "entries": [_styrke(), _styrke("styrke-fs4-b-2r")]},
        {"date": d2, "action": "set_day", "entries": []},
    ])
    assert dates == [d1, d2]
    assert [e["templateId"] for e in _day(sim, d1)["entries"]] == ["styrke-fs4-a-2r", "styrke-fs4-b-2r"]
    assert _day(sim, d2)["entries"] == []
    ids = [e["id"] for d in sim["athletes"]["kennet"]["days"] for e in d["entries"]]
    assert len(ids) == len(set(ids))
    assert all(len(e["id"]) == 8 for e in _day(sim, d1)["entries"])
    # input urørt
    assert _day(plan, d2)["entries"] == _day(PLAN, d2)["entries"]


def test_set_day_keeps_done_entries():
    plan = _plan()
    d1, = _future_free_dates(plan, 1)
    day = _day(plan, d1)
    day["entries"].insert(0, {"id": "deadbee1", "workout": {"name": "Gjort", "type": "Run"}, "done": True})
    sim, _ = proposals.apply_changes(plan, [{"date": d1, "action": "set_day", "entries": [_styrke()]}])
    ents = _day(sim, d1)["entries"]
    assert ents[0]["id"] == "deadbee1" and ents[0]["done"] is True
    assert ents[1]["templateId"] == "styrke-fs4-a-2r"


def test_set_day_reuses_id_for_unchanged_workout():
    """Kun note ændret på et kælderpas -> samme entry-id (ingen churn i Intervals/Outlook-historik)."""
    plan = _plan()
    d_iso, e = next((d["date"], e) for d in plan["athletes"]["kennet"]["days"]
                    if d["date"] > "2026-10-25"
                    for e in d["entries"] if e.get("libraryId"))
    spec = {k: v for k, v in e.items() if k != "id"}
    spec["note"] = "ny note"
    sim, _ = proposals.apply_changes(plan, [{"date": d_iso, "action": "set_day", "entries": [spec]}])
    new = _day(sim, d_iso)["entries"]
    assert [x["id"] for x in new] == [e["id"]]
    assert new[0]["note"] == "ny note"


def test_set_day_creates_missing_day():
    plan = _plan()
    sim, dates = proposals.apply_changes(plan, [{"date": "2027-12-24", "action": "set_day",
                                                 "entries": [_styrke()]}])
    assert _day(sim, "2027-12-24")["entries"][0]["templateId"] == "styrke-fs4-a-2r"
    ds = [d["date"] for d in sim["athletes"]["kennet"]["days"]]
    assert ds == sorted(ds)


def test_set_day_time_writes_and_clears_time_override():
    """27/9-2026: set_day.time -> athletes.kennet.timeOverrides[dato]."""
    plan = _plan()
    ch = {"date": "2027-12-24", "action": "set_day", "entries": [_styrke()], "time": {"WeightTraining": [16, 15]}}
    proposals.validate(_prop([ch]))
    sim, _ = proposals.apply_changes(plan, [ch])
    assert sim["athletes"]["kennet"]["timeOverrides"]["2027-12-24"] == {"WeightTraining": [16, 15]}
    assert "2027-12-24" not in plan["athletes"]["kennet"].get("timeOverrides", {})   # input urørt
    sim2, _ = proposals.apply_changes(sim, [{**ch, "time": None}])
    assert "2027-12-24" not in sim2["athletes"]["kennet"]["timeOverrides"]
    sim3, _ = proposals.apply_changes(sim, [{k: v for k, v in ch.items() if k != "time"}])
    assert sim3["athletes"]["kennet"]["timeOverrides"]["2027-12-24"] == {"WeightTraining": [16, 15]}


# -- validate -------------------------------------------------------------------

@pytest.mark.parametrize("bad", [
    {"status": "maybe"},
    {"changes": [{"date": "2026-10-01", "action": "move", "entries": []}]},
    {"changes": [{"date": "1/10", "action": "set_day", "entries": []}]},
    {"changes": [{"date": "2026-10-01", "action": "set_day", "entries": []},
                 {"date": "2026-10-01", "action": "set_day", "entries": []}]},
    {"changes": [{"date": "2026-10-01", "action": "set_day", "entries": [{"workout": {"name": "x"}}]}]},
    {"changes": [{"date": "2026-10-01", "action": "set_day", "entries": [], "time": "16:15"}]},
    {"changes": [{"date": "2026-10-01", "action": "set_day", "entries": [], "time": [25, 0]}]},
    {"changes": [{"date": "2026-10-01", "action": "set_day", "entries": [], "time": {"Ride": [16]}}]},
])
def test_validate_rejects(bad):
    p = _prop([])
    p.update(bad)
    with pytest.raises(ValueError):
        proposals.validate(p)


def test_pid_from_entry_id():
    assert proposals.pid_from_entry_id("proposal:2026-09-07-uge3-8") == "2026-09-07-uge3-8"
    for bad in ("2026-09-07-uge3-8", "proposal:", ""):
        with pytest.raises(ValueError):
            proposals.pid_from_entry_id(bad)


# -- gennem edit_apply (samme vej som live) --------------------------------------

def test_apply_proposal_via_edit_apply_ok():
    plan = _plan()
    d1, d2 = _future_free_dates(plan)
    prop = _prop([{"date": d1, "action": "set_day", "entries": [_styrke()]},
                  {"date": d2, "action": "set_day", "entries": []}])
    res = edit_apply.apply_edit(json.dumps(plan), "apply_proposal", "proposal:t-1", {"proposal": prop})
    assert res["status"] == "ok", res["gate"]
    assert res["dates_changed"] == [d1, d2]
    assert res["proposal_id"] == "t-1"
    new = json.loads(res["new_plan_raw"])
    assert _day(new, d1)["entries"][0]["templateId"] == "styrke-fs4-a-2r"
    assert _day(new, d2)["entries"] == []


def test_apply_proposal_rejects_on_check_week_violation():
    """Tre hårde kælderpas i én uge -> bike_library.check_week bryder -> reject."""
    plan = _plan()
    # sidste mandag i planen (26/10) — læg hårde pas man/ons/fre
    from datetime import date, timedelta
    mon = max(d["date"] for d in plan["athletes"]["kennet"]["days"]
              if date.fromisoformat(d["date"]).weekday() == 0)
    m = date.fromisoformat(mon)
    changes = []
    for off, wid in ((0, "tae_3x12"), (2, "tae_over_unders"), (4, "tae_3x12")):
        t = edit_apply._find_template(wid)
        changes.append({"date": (m + timedelta(days=off)).isoformat(), "action": "set_day",
                        "entries": [{"workout": {k: t[k] for k in ("name", "type", "moving_time", "description")},
                                     "libraryId": wid}]})
    # øvrige dage i ugen tømmes så kun de tre pas tæller
    for off in (1, 3, 5, 6):
        changes.append({"date": (m + timedelta(days=off)).isoformat(), "action": "set_day", "entries": []})
    res = edit_apply.apply_edit(json.dumps(plan), "apply_proposal", "proposal:t-1",
                                {"proposal": _prop(changes)}, confirmed_warn=True)
    assert res["status"] == "reject"
    assert "kælderregel" in res["gate"]["msg"]
    assert "hårde pas" in res["gate"]["msg"]
    assert "new_plan_raw" not in res


def test_apply_proposal_refuses_decided_and_mismatched():
    plan = _plan()
    d1, = _future_free_dates(plan, 1)
    prop = _prop([{"date": d1, "action": "set_day", "entries": []}], status="accepted")
    with pytest.raises(ValueError, match="allerede afgjort"):
        edit_apply.apply_edit(json.dumps(plan), "apply_proposal", "proposal:t-1", {"proposal": prop})
    prop["status"] = "pending"
    with pytest.raises(ValueError, match="matcher ikke"):
        edit_apply.apply_edit(json.dumps(plan), "apply_proposal", "proposal:andet", {"proposal": prop})


def test_reject_proposal_changes_nothing():
    plan = _plan()
    d1, = _future_free_dates(plan, 1)
    prop = _prop([{"date": d1, "action": "set_day", "entries": []}])
    res = edit_apply.apply_edit(json.dumps(plan), "reject_proposal", "proposal:t-1",
                                {"proposal": prop, "reason": "nej"})
    assert res["status"] == "ok" and res["dates_changed"] == [] and res["proposal_id"] == "t-1"
    assert json.loads(res["new_plan_raw"]) == plan


def test_apply_proposal_loads_file_from_dir(tmp_path):
    plan = _plan()
    d1, = _future_free_dates(plan, 1)
    prop = _prop([{"date": d1, "action": "set_day", "entries": [_styrke()]}], pid="fil-1")
    proposals.save(prop, tmp_path)
    assert proposals.load("fil-1", tmp_path)["id"] == "fil-1"
    assert [p["id"] for p in proposals.list_pending(tmp_path)] == ["fil-1"]
    with pytest.raises(ValueError, match="findes ikke"):
        proposals.load("nix", tmp_path)


# -- offline anvendelse = live-koden ------------------------------------------

def test_apply_offline_writes_plan_and_status(tmp_path):
    plan = _plan()
    d1, = _future_free_dates(plan, 1)
    prop = _prop([{"date": d1, "action": "set_day", "entries": [_styrke()]}], pid="off-1")
    proposals.save(prop, tmp_path)
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    res = proposals.apply_offline("off-1", plan_path=plan_path, root=tmp_path)
    assert res["status"] == "ok"
    new = json.loads(plan_path.read_text(encoding="utf-8"))
    assert _day(new, d1)["entries"][0]["templateId"] == "styrke-fs4-a-2r"
    saved = proposals.load("off-1", tmp_path)
    assert saved["status"] == "applied-offline"
    assert saved["result"]["dates_changed"] == [d1] and saved["decidedAt"]
    # anden gang: allerede afgjort
    with pytest.raises(ValueError, match="allerede afgjort"):
        proposals.apply_offline("off-1", plan_path=plan_path, root=tmp_path)


# -- data.json-visning ----------------------------------------------------------

def test_summarize_for_data_before_after_per_week():
    plan = _plan()
    d1, d2 = _future_free_dates(plan)
    before1 = [e["workout"]["name"] for e in _day(plan, d1)["entries"] if e.get("workout")]
    prop = _prop([{"date": d1, "action": "set_day", "entries": [_styrke()]},
                  {"date": d2, "action": "set_day", "entries": []}])
    s = proposals.summarize_for_data(plan, prop)
    assert s["id"] == "t-1" and s["status"] == "pending" and s["summary"] == ["s"]
    days = {d["date"]: d for w in s["weeks"] for d in w["days"]}
    assert days[d1]["before"] == before1
    assert days[d1]["after"] == ["Styrke A · Functional 4 · 2 runder"]
    assert days[d2]["after"] == []
    for w in s["weeks"]:
        assert isinstance(w["isoWeek"], int) and w["start"] <= w["days"][0]["date"]


def test_build_data_proposals_only_pending(tmp_path):
    plan = _plan()
    d1, = _future_free_dates(plan, 1)
    proposals.save(_prop([{"date": d1, "action": "set_day", "entries": []}], pid="p-1"), tmp_path)
    proposals.save(_prop([{"date": d1, "action": "set_day", "entries": []}], pid="p-2",
                         status="rejected"), tmp_path)
    (tmp_path / "defekt.json").write_text("{", encoding="utf-8")
    out = proposals.build_data_proposals(plan, tmp_path)
    assert [p["id"] for p in out] == ["p-1"]
    assert proposals.build_data_proposals(plan, tmp_path / "findes-ikke") == []


def test_data_proposals_matches_data_schema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT / "schemas" / "data.schema.json").read_text(encoding="utf-8"))
    plan = _plan()
    d1, = _future_free_dates(plan, 1)
    proposals.save(_prop([{"date": d1, "action": "set_day", "entries": [_styrke()]}], pid="p-1"), tmp_path)
    out = proposals.build_data_proposals(plan, tmp_path)
    sub = {"type": "object", "properties": {"proposals": schema["properties"]["proposals"]}}
    assert not list(jsonschema.Draft202012Validator(sub).iter_errors({"proposals": out}))
    # og et brud fanges: status skal være pending
    out[0]["status"] = "accepted"
    assert list(jsonschema.Draft202012Validator(sub).iter_errors({"proposals": out}))


# -- de rigtige forslag (uge 3-8 fra blok 9; uge 39-53 fra blok 11) ----------
# Blok 11 (11/9-2026) overskrev uge 3-8 med TMB-rammen: lang tur søndag, svøm
# 1×/uge, VO2-blok uge 45-51. Forslaget fra blok 9 bevares som historik.
REAL_PROPOSAL_11 = ROOT / "data" / "proposals" / "2026-09-11-uge39-53.json"


def test_real_proposal_blok9_is_history():
    prop = json.loads(REAL_PROPOSAL.read_text(encoding="utf-8"))
    proposals.validate(prop)
    assert prop["status"] == "applied-offline"
    assert len(prop["changes"]) == 20


def _later_weeks(prop: dict) -> set:
    """ISO-uger som et senere accepteret forslag har skrevet om (Mallorca uge 43,
    genstart efter virus uge 44-48 …). set_week_targets/set_goals har ingen dato."""
    later = set()
    for f in (ROOT / "data" / "proposals").glob("*.json"):
        q = json.loads(f.read_text(encoding="utf-8"))
        if q.get("createdAt", "") > prop["createdAt"] and q.get("status") in ("accepted", "applied-offline"):
            later |= {date.fromisoformat(c["date"]).isocalendar()[1] for c in q["changes"] if c.get("date")}
    return later


def test_real_proposal_blok11_applied_offline_and_plan_matches():
    prop = json.loads(REAL_PROPOSAL_11.read_text(encoding="utf-8"))
    proposals.validate(prop)
    assert prop["status"] == "applied-offline"
    assert len(prop["changes"]) == 105                     # 15 uger × 7 dage
    assert prop["changes"][0]["date"] == "2026-09-21"
    assert prop["changes"][-1]["date"] == "2027-01-03"
    # Uger som senere forslag har skrevet om (fx uge 40 Mallorca) testes ikke mod skabelonen
    later = _later_weeks(prop)
    by_week = {}
    for d in PLAN["athletes"]["kennet"]["days"]:
        if "2026-09-21" <= d["date"] <= "2027-01-03":
            wk = date.fromisoformat(d["date"]).isocalendar()[1]
            if wk in later:
                continue
            for e in d["entries"]:
                wo = e.get("workout") or {}
                by_week.setdefault(wk, []).append((d["date"], wo.get("type"), e.get("libraryId"), e.get("templateId")))
                if wo.get("type") == "WeightTraining":
                    # 3 runder (45 min) i build-uger fra uge 42 — forslag 2026-09-24
                    assert e.get("templateId") in ("styrke-fs4-a-2r", "styrke-fs4-b-2r",
                                                   "styrke-fs4-a-3r", "styrke-fs4-b-3r"), d["date"]
                if e.get("libraryId"):
                    assert e["libraryId"] in bike_library.ids(), d["date"]
    for wk, rows in by_week.items():
        assert sum(1 for r in rows if r[1] == "Swim") == 1, ("svøm 1×/uge", wk)
        assert sum(1 for r in rows if r[1] == "WeightTraining") == 2, ("styrke 2×/uge", wk)
        sundays = [r for r in rows if date.fromisoformat(r[0]).weekday() == 6]
        assert sundays and sundays[0][1] == "Ride", ("lang tur søndag", wk)
    # kælderreglen holder i alle 15 uger
    assert proposals.check_weeks(PLAN, [c["date"] for c in prop["changes"]]) == []


def test_real_proposal_blok11_quotas():
    quota = {"2026-09-21": (0, 0), "2026-09-28": (0, 0), "2026-10-05": (1, 0),   # FTP-test flyttet 24/9 -> 8/10 "2026-10-12": (0, 2),
             "2026-10-19": (2, 0), "2026-10-26": (0, 0), "2026-11-02": (1, 0), "2026-11-09": (1, 2),
             "2026-11-16": (1, 0), "2026-11-23": (0, 0), "2026-11-30": (2, 0), "2026-12-07": (1, 1),
             "2026-12-14": (1, 1), "2026-12-21": (0, 0), "2026-12-28": (1, 0)}
    later = _later_weeks(json.loads(REAL_PROPOSAL_11.read_text(encoding="utf-8")))
    for start, (h, m) in quota.items():
        if date.fromisoformat(start).isocalendar()[1] in later:
            continue                     # skrevet om af et senere forslag
        c = proposals.week_load_counts(PLAN, "kennet", start)
        assert (c["haard"], c["moderat"]) == (h, m), (start, c)


# -- set_goals (27/10-2026) ---------------------------------------------------

def _goals_prop(goals, pid="g-1", program="tds-2027"):
    return {"id": pid, "title": "mål", "status": "pending",
            "changes": [{"action": "set_goals", "programId": program, "goals": goals}]}


def test_set_goals_applies_to_program_only():
    plan = _plan()
    before_days = json.dumps(plan["athletes"], sort_keys=True)
    before_goals = copy.deepcopy(plan["programs"]["tds-2027"]["goals"])
    prop = _goals_prop({"weightKg": 66.5, "bodyFatPct": 17})
    proposals.validate(prop)
    sim, dates = proposals.apply_changes(plan, prop["changes"])
    assert dates == []
    g = sim["programs"]["tds-2027"]["goals"]
    assert g["weightKg"] == 66.5 and g["bodyFatPct"] == 17
    assert g.get("strengthPerWeek") == plan["programs"]["tds-2027"]["goals"].get("strengthPerWeek")
    assert json.dumps(sim["athletes"], sort_keys=True) == before_days
    assert plan["programs"]["tds-2027"]["goals"] == before_goals              # input urørt


@pytest.mark.parametrize("goals", [{}, {"weightKg": 6.95}, {"bodyFatPct": 190},
                                   {"sleepHours": 8}, {"weightKg": True}, {"weightKg": "69"}])
def test_set_goals_rejects_bad_values(goals):
    with pytest.raises(ValueError):
        proposals.validate(_goals_prop(goals))


def test_set_goals_unknown_program():
    with pytest.raises(ValueError):
        proposals.apply_changes(_plan(), _goals_prop({"weightKg": 70}, program="findes-ikke")["changes"])


def test_set_goals_through_edit_apply():
    raw = json.dumps(_plan(), ensure_ascii=False)
    prop = _goals_prop({"weightKg": 69.5, "bodyFatPct": 19})
    res = edit_apply.apply_edit(raw, "apply_proposal", "proposal:g-1", {"proposal": prop})
    assert res["status"] == "ok", res
    new = json.loads(res["new_plan_raw"])
    assert new["programs"]["tds-2027"]["goals"]["weightKg"] == 69.5


def test_set_goals_schema():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT / "schemas" / "proposal.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    assert not list(v.iter_errors(_goals_prop({"weightKg": 69.5, "bodyFatPct": 19})))
    assert list(v.iter_errors(_goals_prop({"sleepHours": 8})))


# -- set_weight_plan (27/10-2026) ---------------------------------------------

WP_NEW = {"startKg": 72.0, "bodyFatPctStart": 22.2, "cutStartsFrom": "2026-11-02",
          "targetKg": 69.5, "bodyFatPctTarget": 19, "targetDate": "2027-01-01",
          "maxLossPerWeekKg": 0.35, "holdFromMonth": "2027-01", "note": "test"}


def _wp_prop(wp, pid="w-1", program="tds-2027"):
    return {"id": pid, "title": "glidesti", "status": "pending",
            "changes": [{"action": "set_weight_plan", "programId": program, "weightPlan": wp}]}


def test_set_weight_plan_merges_and_moves_glidepath():
    from modules import body
    plan = _plan()
    before_wp = copy.deepcopy(plan["programs"]["tds-2027"]["weightPlan"])
    prop = _wp_prop(WP_NEW)
    proposals.validate(prop)
    sim, dates = proposals.apply_changes(plan, prop["changes"])
    assert dates == []
    wp = sim["programs"]["tds-2027"]["weightPlan"]
    assert wp["startKg"] == 72.0 and wp["targetDate"] == "2027-01-01"
    assert body.phase_for(wp, "2026-10-28") == "pre"
    assert body.phase_for(wp, "2026-11-10") == "cut"
    assert body.phase_for(wp, "2027-01-02") == "hold"
    assert body.expected_kg(wp, "2026-11-02") == 72.0
    # 29 af 60 dage: 72,0 − 2,5 × 29/60 = 70,79
    assert abs(body.expected_kg(wp, "2026-12-01") - 70.79) < 0.01
    assert body.expected_kg(wp, "2027-01-01") == 69.5
    assert plan["programs"]["tds-2027"]["weightPlan"] == before_wp            # input urørt


def test_set_weight_plan_partial_keeps_other_fields():
    plan = _plan()
    sim, _ = proposals.apply_changes(plan, _wp_prop({"targetKg": 70})["changes"])
    wp = sim["programs"]["tds-2027"]["weightPlan"]
    assert wp["targetKg"] == 70 and wp["startKg"] == plan["programs"]["tds-2027"]["weightPlan"]["startKg"]


@pytest.mark.parametrize("wp", [{}, {"startKg": 7.2}, {"cutStartsFrom": "2/11"}, {"holdFromMonth": "2027-1-1"},
                                {"foo": 1}, {"note": 3}, {"maxLossPerWeekKg": 2},
                                {"cutStartsFrom": "2027-02-01", "targetDate": "2027-01-01"}])
def test_set_weight_plan_rejects_bad_values(wp):
    with pytest.raises(ValueError):
        proposals.validate(_wp_prop(wp))


def test_set_weight_plan_rejects_inverted_merge():
    # kun targetDate før den eksisterende cutStartsFrom (21/9) -> fanges ved anvendelse
    with pytest.raises(ValueError):
        proposals.apply_changes(_plan(), _wp_prop({"targetDate": "2026-09-01"})["changes"])


def test_set_weight_plan_through_edit_apply_and_schema():
    jsonschema = pytest.importorskip("jsonschema")
    raw = json.dumps(_plan(), ensure_ascii=False)
    res = edit_apply.apply_edit(raw, "apply_proposal", "proposal:w-1", {"proposal": _wp_prop(WP_NEW)})
    assert res["status"] == "ok", res
    schema = json.loads((ROOT / "schemas" / "proposal.schema.json").read_text(encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    assert not list(v.iter_errors(_wp_prop(WP_NEW)))
    assert list(v.iter_errors(_wp_prop({"foo": 1})))


# -- 27/11-2026: ugemetadata i set_week_targets + set_travel -------------------

def _week(plan, pid, wk):
    return next(w for w in plan["programs"][pid]["weeks"] if w["week"] == wk)


def _season(plan, wk):
    return next(w for w in plan["season2027"]["weeks"] if w["week"] == wk)


def test_week_targets_saetter_metadata_og_spejler_i_season2027():
    plan = _plan()
    before = _week(plan, "tds-2027", 28)
    blocktype_before = before["blockType"]
    # Vaerdier der ikke findes i planen i forvejen (fund 11): ellers bestaar
    # assertionerne ogsaa hvis _apply_week_targets ikke gjorde noget.
    ch = {"action": "set_week_targets", "programId": "tds-2027", "week": 28,
          "ctlTarget": 41, "tssTarget": 199, "blockType": "PEAK",
          "location": "Testbjerget", "purpose": "testformaal",
          "keySession": "testpas", "quota": {"haard": 1, "moderat": 0}}
    proposals.validate(_prop([ch]))
    sim, dates = proposals.apply_changes(plan, [ch])
    assert dates == []                              # ingen dage -> ingen sync
    wk = _week(sim, "tds-2027", 28)
    assert (wk["ctlTarget"], wk["tssTarget"]) == (41, 199)
    assert wk["blockType"] == "PEAK" and wk["location"] == "Testbjerget"
    assert wk["keySession"] == "testpas" and wk["quota"] == {"haard": 1, "moderat": 0}
    twin = _season(sim, 28)
    assert twin["start"] == wk["start"]             # spejling kraever samme startdato
    assert twin["blockType"] == "PEAK" and twin["location"] == "Testbjerget"
    assert twin["ctlTarget"] == _season(plan, 28)["ctlTarget"]   # tal spejles IKKE
    assert _week(plan, "tds-2027", 28)["blockType"] == blocktype_before   # input urort


def test_week_targets_mirror_fra_og_none_fjerner_felt():
    plan = _plan()
    twin_foer = dict(_season(plan, 30))
    ch = {"action": "set_week_targets", "programId": "tds-2027", "week": 30,
          "blockType": "PEAK", "note": None, "keySession": None, "mirrorSeason": False}
    proposals.validate(_prop([ch]))
    sim, _ = proposals.apply_changes(plan, [ch])
    wk = _week(sim, "tds-2027", 30)
    assert wk["blockType"] == "PEAK" and "note" not in wk and "keySession" not in wk
    assert _season(sim, 30) == twin_foer          # season2027 helt urort


def test_week_targets_metadata_alene_er_nok_men_tomt_afvises():
    proposals.validate(_prop([{"action": "set_week_targets", "programId": "tds-2027",
                               "week": 28, "purpose": "kun tekst"}]))
    with pytest.raises(ValueError, match="metafelt"):
        proposals.validate(_prop([{"action": "set_week_targets",
                                   "programId": "tds-2027", "week": 28}]))
    with pytest.raises(ValueError, match="ikke-tom tekst"):
        proposals.validate(_prop([{"action": "set_week_targets", "programId": "tds-2027",
                                   "week": 28, "location": "  "}]))
    with pytest.raises(ValueError, match="ukendt quota-nøgle"):
        proposals.validate(_prop([{"action": "set_week_targets", "programId": "tds-2027",
                                   "week": 28, "quota": {"let": 1}}]))


def test_set_travel_upsert_opdaterer_og_tilfoejer_sorteret():
    plan = _plan()
    n_before = len(plan["travel"])
    # Vaelg et eksisterende ophold dynamisk (fund 11) — labels kan aendres via forslag
    kendt = plan["travel"][0]
    kendt_label, kendt_start = kendt["label"], kendt["start"]
    ny_end = "2099-12-31"
    ch = {"action": "set_travel", "travel": [
        {"label": kendt_label, "end": ny_end},
        {"label": "Testlejr Andorra", "start": "2027-06-20", "end": "2027-06-27",
         "travel_home_date": "2027-06-27", "label_during": "på testlejr"}]}
    proposals.validate(_prop([ch]))
    sim, dates = proposals.apply_changes(plan, [ch])
    assert dates == []
    travel = sim["travel"]
    assert len(travel) == n_before + 1
    assert [t["start"] for t in travel] == sorted(t["start"] for t in travel)
    flettet = next(t for t in travel if t["label"] == kendt_label)
    assert flettet["end"] == ny_end and flettet["start"] == kendt_start   # patch, ikke erstat
    assert len(plan["travel"]) == n_before                                # input urort


def test_set_travel_giver_camp_uge_i_friel_gaten():
    """Et nyt Mallorca-ophold skal gore ugen til camp-uge (TSB-gulv -35)."""
    from modules import friel
    plan = _plan()
    prog = plan["programs"]["tds-2027"]
    foer = friel._camp_weeks(plan, prog)
    # find en programuge der IKKE allerede er camp-uge
    kandidat = next(w for w in prog["weeks"]
                    if w["week"] not in foer and w["start"] > "2027-06-01")
    start = kandidat["start"]
    sim, _ = proposals.apply_changes(plan, [{"action": "set_travel", "travel": [
        {"label": "Mallorca testlejr", "start": start, "end": start}]}])
    efter = friel._camp_weeks(sim, prog)
    assert kandidat["week"] in efter and kandidat["week"] not in foer
    assert foer < efter                      # ingen uger forsvandt


def test_set_travel_afviser_daarlige_datoer_og_ukendte_felter():
    with pytest.raises(ValueError, match="end ligger før start"):
        proposals.validate(_prop([{"action": "set_travel", "travel": [
            {"label": "x", "start": "2027-03-14", "end": "2027-03-01"}]}]))
    with pytest.raises(ValueError, match="ugyldig dato"):
        proposals.validate(_prop([{"action": "set_travel", "travel": [
            {"label": "x", "start": "14-03-2027"}]}]))
    with pytest.raises(ValueError, match="ukendte felter"):
        proposals.validate(_prop([{"action": "set_travel", "travel": [
            {"label": "x", "start": "2027-03-14", "hoteller": "ja"}]}]))
    with pytest.raises(ValueError, match="optræder to gange"):
        proposals.validate(_prop([{"action": "set_travel", "travel": [
            {"label": "x", "start": "2027-03-14"}, {"label": "x", "start": "2027-04-11"}]}]))


def test_set_travel_nyt_ophold_uden_start_afvises_i_apply():
    plan = _plan()
    ch = {"action": "set_travel", "travel": [{"label": "Ukendt tur", "end": "2027-03-21"}]}
    proposals.validate(_prop([ch]))          # shape er ok — label findes maaske
    with pytest.raises(ValueError, match="start mangler for nyt ophold"):
        proposals.apply_changes(plan, [ch])


def test_set_actuals_flytter_feltet_til_det_rigtige_program():
    """27/11-2026: feltet laa fast paa medoc-2026, saa ingen uge i tds-2027 blev
    regnet som historisk og flag fra september stod stadig som aktuelle."""
    from modules import programs as _programs
    plan = _plan()
    # Udgangspunktet saettes HER, ikke laant fra den rigtige plan.json: feltet
    # kan nu flyttes med et forslag, og testen blev roed da det skete.
    plan["athletes"]["kennet"]["actualsThroughWeek"] = 8
    plan["athletes"]["kennet"]["actualsThroughWeekProgram"] = "medoc-2026"
    prog = plan["programs"]["tds-2027"]
    assert _programs.actuals_through_week(plan, "kennet", prog) == 0   # foer
    ch = {"action": "set_actuals", "programId": "tds-2027", "throughWeek": 11}
    proposals.validate(_prop([ch]))
    sim, dates = proposals.apply_changes(plan, [ch])
    assert dates == []
    ath = sim["athletes"]["kennet"]
    assert ath["actualsThroughWeek"] == 11
    assert ath["actualsThroughWeekProgram"] == "tds-2027"
    assert _programs.actuals_through_week(sim, "kennet", sim["programs"]["tds-2027"]) == 11
    assert plan["athletes"]["kennet"]["actualsThroughWeekProgram"] == "medoc-2026"  # input urørt


def test_set_actuals_afviser_ugyldige_vaerdier():
    with pytest.raises(ValueError, match="programId mangler"):
        proposals.validate(_prop([{"action": "set_actuals", "throughWeek": 4}]))
    with pytest.raises(ValueError, match="ugyldig throughWeek"):
        proposals.validate(_prop([{"action": "set_actuals", "programId": "tds-2027",
                                   "throughWeek": -1}]))
    # et tal over programmets laengde ville gore hele planen historisk
    with pytest.raises(ValueError, match="er over"):
        proposals.apply_changes(_plan(), [{"action": "set_actuals",
                                           "programId": "tds-2027", "throughWeek": 999}])
    with pytest.raises(ValueError, match="findes ikke i plan.programs"):
        proposals.apply_changes(_plan(), [{"action": "set_actuals",
                                           "programId": "findes-ikke", "throughWeek": 1}])


# -- 28/11-2026: set_season (faseliste + saesonmaal) --------------------------

def _faser(**kw):
    """To faser der daekker hele tds-2027 uden huller."""
    n = _plan()["programs"]["tds-2027"]["totalWeeks"]
    return [{"name": "Preparation", "weekFrom": 1, "weekTo": 17,
             "ftpTarget": kw.get("ftp1", 262), "wkgTarget": kw.get("wkg1", 3.6)},
            {"name": "Build 1", "weekFrom": 18, "weekTo": n,
             "ftpTarget": kw.get("ftp2", 295), "wkgTarget": kw.get("wkg2", 4.28)}]


def test_set_season_skriver_faser_begge_steder_og_saesonmaal():
    """phases ligger bade paa programmet og i season2027 — de to kopier maa
    ikke drive fra hinanden (samme faelde som travel_days.json)."""
    plan = _plan()
    ch = {"action": "set_season", "programId": "tds-2027", "phases": _faser(),
          "season": {"ctlPeak": 80, "ctlAtRace": 72, "wkgTarget": 4.28}}
    proposals.validate(_prop([ch]))
    sim, dates = proposals.apply_changes(plan, [ch])
    assert dates == []
    assert [f["name"] for f in sim["programs"]["tds-2027"]["phases"]] == ["Preparation", "Build 1"]
    assert sim["programs"]["tds-2027"]["phases"] == sim["season2027"]["phases"]
    assert sim["season2027"]["ctlPeak"] == 80 and sim["season2027"]["ctlAtRace"] == 72
    assert sim["season2027"]["wkgTarget"] == 4.28
    # input urørt
    assert len(plan["programs"]["tds-2027"]["phases"]) != 2


def test_set_season_kraever_daekning_uden_huller():
    """ftp_track.phase_for() slaar op i daekningen — et hul giver 'ingen fase'
    og dermed intet maal paa FTP-kortet."""
    n = _plan()["programs"]["tds-2027"]["totalWeeks"]
    with pytest.raises(ValueError, match="uden huller"):
        proposals.validate(_prop([{"action": "set_season", "programId": "tds-2027",
                                   "phases": [{"name": "Build 1", "weekFrom": 2, "weekTo": n}]}]))
    with pytest.raises(ValueError, match="uden huller"):
        proposals.validate(_prop([{"action": "set_season", "programId": "tds-2027", "phases": [
            {"name": "Preparation", "weekFrom": 1, "weekTo": 10},
            {"name": "Build 1", "weekFrom": 12, "weekTo": n}]}]))
    with pytest.raises(ValueError, match="har .* uger"):
        proposals.apply_changes(_plan(), [{"action": "set_season", "programId": "tds-2027",
                                           "phases": [{"name": "Build 1", "weekFrom": 1,
                                                       "weekTo": n - 1}]}])


def test_set_season_afviser_ukendte_navne_og_vaerdier():
    n = _plan()["programs"]["tds-2027"]["totalWeeks"]
    with pytest.raises(ValueError, match="ukendt fasenavn"):
        proposals.validate(_prop([{"action": "set_season", "programId": "tds-2027",
                                   "phases": [{"name": "Fantasi", "weekFrom": 1, "weekTo": n}]}]))
    with pytest.raises(ValueError, match="wkgTarget"):
        proposals.validate(_prop([{"action": "set_season", "programId": "tds-2027",
                                   "phases": [{"name": "Build 1", "weekFrom": 1, "weekTo": n,
                                               "wkgTarget": 42}]}]))
    with pytest.raises(ValueError, match="ukendt sæsonfelt"):
        proposals.validate(_prop([{"action": "set_season", "programId": "tds-2027",
                                   "season": {"ctlTop": 80}}]))
    with pytest.raises(ValueError, match="skal være et tal"):
        proposals.validate(_prop([{"action": "set_season", "programId": "tds-2027",
                                   "season": {"ctlPeak": "firs"}}]))
    with pytest.raises(ValueError, match="angiv phases, season"):
        proposals.validate(_prop([{"action": "set_season", "programId": "tds-2027"}]))


def test_set_season_kan_saette_saesonmaal_alene():
    plan = _plan()
    faser_foer = plan["programs"]["tds-2027"]["phases"]
    ch = {"action": "set_season", "programId": "tds-2027", "season": {"ctlPeak": 80}}
    proposals.validate(_prop([ch]))
    sim, _ = proposals.apply_changes(plan, [ch])
    assert sim["season2027"]["ctlPeak"] == 80
    assert sim["programs"]["tds-2027"]["phases"] == faser_foer   # faserne urørt


def _sl_plan():
    """Fixture: to faser, tre uger, ét løb. Egne tal — ikke lånt fra plan.json,
    så et forslag på den rigtige plan ikke kan gøre testen rød."""
    return {
        "programs": {
            "p1": {
                "id": "p1", "totalWeeks": 3,
                "phases": [
                    {"name": "Base", "weekFrom": 1, "weekTo": 2,
                     "ftpTarget": 200, "wkgTarget": 3.0},
                    {"name": "Build", "weekFrom": 3, "weekTo": 3,
                     "ftpTarget": 220, "wkgTarget": 3.3},
                ],
                "weeks": [
                    {"week": 1, "start": "2027-01-04", "ftpTarget": 111, "wkgTarget": 1.1},
                    {"week": 2, "start": "2027-01-11", "ftpTarget": 200, "wkgTarget": 3.0},
                    {"week": 3, "start": "2027-01-18", "ftpTarget": 222, "wkgTarget": 2.2},
                ],
                "weightPlan": {"startKg": 80.0, "targetKg": 75.0},
            }
        },
        "season2027": {"weightPlan": {"startKg": 90.0, "targetKg": 60.0}},
        "athletes": {"kennet": {"days": []}},
    }


def test_season_lines_viser_nyt_loeb_og_antal_uger():
    """Et set_season-forslag skal fortælle hvad det gør. 28/11-2026 kunne det
    tilføje et løb og omskrive 51 ugers FTP-mål uden at kortet viste andet end
    ugemålet."""
    plan = _sl_plan()
    faser = plan["programs"]["p1"]["phases"]
    ch = [{"action": "set_season", "programId": "p1",
           "phases": faser,
           "races": [{"name": "Testløb", "date": "2027-02-01", "priority": "C"}],
           "weightPlan": plan["programs"]["p1"]["weightPlan"]}]
    linjer = proposals._season_lines(plan, ch)
    tekst = " | ".join(linjer)
    assert "Testløb" in tekst and "C-løb" in tekst
    # uge 1 (111/1.1) og uge 3 (222/2.2) afviger, uge 2 (200/3.0) gør ikke
    assert "2 ugers" in tekst, tekst
    assert "Vægtplanen" in tekst
    # faserne er uændrede, så faseinddelingen må ikke meldes som ændret
    assert "Faseinddelingen" not in tekst


def test_season_lines_tier_naar_intet_aendres():
    """Ingen stoej: et forslag der ikke flytter noget, giver ingen linjer."""
    plan = _sl_plan()
    prog = plan["programs"]["p1"]
    for w in prog["weeks"]:
        f = next(x for x in prog["phases"] if x["weekFrom"] <= w["week"] <= x["weekTo"])
        w["ftpTarget"], w["wkgTarget"] = f["ftpTarget"], f["wkgTarget"]
    plan["season2027"]["weightPlan"] = dict(prog["weightPlan"])
    ch = [{"action": "set_season", "programId": "p1",
           "phases": prog["phases"], "weightPlan": prog["weightPlan"]}]
    assert proposals._season_lines(plan, ch) == []


def test_season_lines_melder_fjernet_loeb():
    plan = _sl_plan()
    plan["programs"]["p1"]["races"] = [
        {"name": "Beholdes", "date": "2027-03-01", "priority": "B"},
        {"name": "Slettes", "date": "2027-04-01", "priority": "C"},
    ]
    ch = [{"action": "set_season", "programId": "p1",
           "races": [{"name": "Beholdes", "date": "2027-03-01", "priority": "B"}]}]
    tekst = " | ".join(proposals._season_lines(plan, ch))
    assert "Løb fjernet: Slettes" in tekst
    assert "Nyt løb" not in tekst


# ── set_season: anvendelses-siden ────────────────────────────────────────────
# QA 28/11-2026: mutationstest viste at 12 af 24 bevidste fejl slap igennem, og
# at ALLE de slupne laa i _apply_season. Testene herunder daekker det.

def _ss_plan():
    """Fixture: to faser, fire uger, begge uge-lister, et loeb. Egne tal."""
    uger = lambda: [
        {"week": 1, "start": "2027-01-04", "phase": "Early Base",
         "ftpTarget": 111, "wkgTarget": 1.1, "ctlTarget": 40, "tssTarget": 300},
        {"week": 2, "start": "2027-01-11", "phase": "Early Base",
         "ftpTarget": 111, "wkgTarget": 1.1, "ctlTarget": 42, "tssTarget": 320},
        {"week": 3, "start": "2027-01-18", "phase": "Early Base",
         "ftpTarget": 111, "wkgTarget": 1.1, "ctlTarget": 44, "tssTarget": 340},
        {"week": 4, "start": "2027-01-25", "phase": "Early Base",
         "ftpTarget": 111, "wkgTarget": 1.1, "ctlTarget": 46, "tssTarget": 360},
    ]
    return {
        "programs": {"p1": {"id": "p1", "start": "2027-01-04", "totalWeeks": 4,
                            "weeks": uger(),
                            "races": [{"name": "Gammelt", "date": "2027-02-01",
                                       "priority": "B"}],
                            "weightPlan": {"startKg": 80.0, "targetKg": 75.0}}},
        "season2027": {"targetRace": "p1", "year": 2027, "weeks": uger(),
                       "weightPlan": {"startKg": 90.0, "targetKg": 60.0},
                       "races": [{"name": "Gammelt", "date": "2027-02-01",
                                  "priority": "B"}]},
        "nextSeason": {"year": 2027,
                       "races": [{"name": "Gammelt", "date": "2027-02-01",
                                  "priority": "B"}]},
        "athletes": {"kennet": {"days": []}},
    }


_SS_FASER = [
    {"name": "Early Base", "weekFrom": 1, "weekTo": 2, "ftpTarget": 200, "wkgTarget": 3.0},
    {"name": "Build 1", "weekFrom": 3, "weekTo": 4, "ftpTarget": 220, "wkgTarget": 3.3},
]


def _ss_anvend(ch, plan=None):
    plan = plan or _ss_plan()
    proposals.validate({"id": "t", "title": "t", "status": "pending", "changes": [ch]})
    sim, _ = proposals.apply_changes(plan, [ch])
    return sim


def test_fase_synk_rammer_begge_ugelister():
    """QA-blokerer 1: synken rettede kun programmets uger, ikke season2027.weeks,
    som baerer de SAMME felter. Forslaget gjorde derfor en test roed naar det
    blev anvendt."""
    sim = _ss_anvend({"action": "set_season", "programId": "p1", "phases": _SS_FASER})
    for hvor in (sim["programs"]["p1"]["weeks"], sim["season2027"]["weeks"]):
        for w in hvor:
            f = next(x for x in _SS_FASER if x["weekFrom"] <= w["week"] <= x["weekTo"])
            assert w["ftpTarget"] == f["ftpTarget"], (hvor is sim["season2027"]["weeks"], w)
            assert w["wkgTarget"] == f["wkgTarget"]


def test_fase_synk_flytter_ogsaa_fasenavnet():
    """QA-blokerer 2: synken flyttede tallene men ikke ugens phase-felt, saa en
    flyttet fasegraense gav ugen nyt tal og gammelt navn. Plan-fanen laeser
    navnet, FTP-kortet laeser faselisten — de ville sige hver sit."""
    sim = _ss_anvend({"action": "set_season", "programId": "p1", "phases": _SS_FASER})
    navne = [(w["week"], w["phase"]) for w in sim["programs"]["p1"]["weeks"]]
    assert navne == [(1, "Early Base"), (2, "Early Base"),
                 (3, "Build 1"), (4, "Build 1")], navne


def test_fase_uden_maal_fjerner_ugens_maal():
    """QA 12: en fase uden ftpTarget efterlod ugerne paa de gamle tal, saa de
    viste 111 som fasemaal samtidig med at der ikke VAR et fasemaal."""
    sim = _ss_anvend({"action": "set_season", "programId": "p1",
                      "phases": [{"name": "Early Base", "weekFrom": 1, "weekTo": 4}]})
    for w in sim["programs"]["p1"]["weeks"]:
        assert "ftpTarget" not in w and "wkgTarget" not in w, w


def test_fase_med_kun_det_ene_maal_afvises():
    with pytest.raises(ValueError, match="både ftpTarget og"):
        proposals.validate({"id": "t", "title": "t", "status": "pending", "changes": [
            {"action": "set_season", "programId": "p1",
             "phases": [{"name": "Early Base", "weekFrom": 1, "weekTo": 4, "ftpTarget": 200}]}]})


def test_races_skrives_til_begge_kopier():
    nye = [{"name": "Gammelt", "date": "2027-02-01", "priority": "B"},
           {"name": "Nyt", "date": "2027-05-01", "priority": "C"}]
    sim = _ss_anvend({"action": "set_season", "programId": "p1", "races": nye})
    assert [r["name"] for r in sim["programs"]["p1"]["races"]] == ["Gammelt", "Nyt"]
    assert [r["name"] for r in sim["nextSeason"]["races"]] == ["Gammelt", "Nyt"]


def test_nextseason_faar_kun_loeb_fra_sit_eget_aar():
    """QA 5: hele programlisten blev kopieret over, saa et 2026-loeb landede i
    2027-saesonens liste."""
    nye = [{"name": "I fjor", "date": "2026-09-20", "priority": "B"},
           {"name": "I aar", "date": "2027-05-01", "priority": "C"}]
    sim = _ss_anvend({"action": "set_season", "programId": "p1", "races": nye})
    assert [r["name"] for r in sim["programs"]["p1"]["races"]] == ["I fjor", "I aar"]
    assert [r["name"] for r in sim["nextSeason"]["races"]] == ["I aar"]


def test_races_dato_skal_vaere_streng():
    """QA-blokerer 3: str() omkring datoen lod et tal slippe igennem, og
    20270307 landede raat i planen. Derefter krakkede programs.next_race."""
    with pytest.raises(ValueError, match="streng"):
        proposals.validate({"id": "t", "title": "t", "status": "pending", "changes": [
            {"action": "set_season", "programId": "p1",
             "races": [{"name": "X", "date": 20270307}]}]})


def test_races_priority_null_afvises():
    with pytest.raises(ValueError, match="A, B eller C"):
        proposals.validate({"id": "t", "title": "t", "status": "pending", "changes": [
            {"action": "set_season", "programId": "p1",
             "races": [{"name": "X", "date": "2027-01-01", "priority": None}]}]})


def test_fase_ftptarget_skal_vaere_heltal():
    """QA 8: koden tog imod en float, men skemaet kraever integer — forslaget
    kunne ikke committes."""
    with pytest.raises(ValueError, match="heltal"):
        proposals.validate({"id": "t", "title": "t", "status": "pending", "changes": [
            {"action": "set_season", "programId": "p1",
             "phases": [{"name": "Early Base", "weekFrom": 1, "weekTo": 4,
                         "ftpTarget": 200.5, "wkgTarget": 3.0}]}]})


def test_weightPlan_i_set_season_valideres_som_i_set_weight_plan():
    """QA 6: {} tomte planen uden protest, og kortet skrev at den var i sync."""
    for wp, moenster in (({}, "ikke-tomt"), ({"startKg": 9999}, "40-150")):
        with pytest.raises(ValueError, match=moenster):
            proposals.validate({"id": "t", "title": "t", "status": "pending", "changes": [
                {"action": "set_season", "programId": "p1", "weightPlan": wp}]})


def test_weightPlan_skrives_kun_til_season2027():
    wp = {"startKg": 80.0, "targetKg": 75.0}
    sim = _ss_anvend({"action": "set_season", "programId": "p1", "weightPlan": wp})
    assert sim["season2027"]["weightPlan"] == wp
    assert sim["programs"]["p1"]["weightPlan"] == wp   # var allerede dette


def test_to_set_season_paa_samme_program_afvises():
    """QA 7: sidste vandt i tavshed, og kortet reklamerede for et loeb der ikke
    fandtes bagefter."""
    with pytest.raises(ValueError, match="optræder to gange"):
        proposals.validate({"id": "t", "title": "t", "status": "pending", "changes": [
            {"action": "set_season", "programId": "p1",
             "races": [{"name": "A", "date": "2027-01-01"}]},
            {"action": "set_season", "programId": "p1",
             "races": [{"name": "B", "date": "2027-02-01"}]}]})


def test_mirrorNumbers_spejler_kun_de_noegler_changen_naevner():
    """QA 10: 'if k in wk' laeste ugens NUVAERENDE vaerdi, saa et forslag der kun
    naevnte tssTarget ogsaa overskrev twin'ens ctlTarget."""
    plan = _ss_plan()
    plan["season2027"]["weeks"][1]["ctlTarget"] = 99     # bevidst forskellig
    sim = _ss_anvend({"action": "set_week_targets", "programId": "p1", "week": 2,
                      "start": "2027-01-11", "tssTarget": 400,
                      "mirrorNumbers": True}, plan)
    twin = sim["season2027"]["weeks"][1]
    assert twin["tssTarget"] == 400
    assert twin["ctlTarget"] == 99, "ctlTarget blev overskrevet uden at nogen bad om det"


def test_mirrorNumbers_uden_twin_er_en_fejl_ikke_en_noop():
    """QA 11: uden twin skete der ingenting, uden fejl og uden kortlinje — man
    troede tallene var bragt i sync."""
    plan = _ss_plan()
    plan["season2027"]["weeks"][1]["start"] = "2027-02-22"   # forskudt
    with pytest.raises(ValueError, match="intet at spejle"):
        _ss_anvend({"action": "set_week_targets", "programId": "p1", "week": 2,
                    "start": "2027-01-11", "ctlTarget": 50,
                    "mirrorNumbers": True}, plan)


def test_season_lines_melder_aendret_dato_og_prioritet():
    """QA 4: kortet sammenlignede kun navne, saa A-loebet kunne flyttes et aar
    og nedgraderes i tavshed."""
    plan = _ss_plan()
    nye = [{"name": "Gammelt", "date": "2028-02-01", "priority": "C"}]
    tekst = " | ".join(proposals._season_lines(
        plan, [{"action": "set_season", "programId": "p1", "races": nye}]))
    assert "2027-02-01 → 2028-02-01" in tekst, tekst
    assert "B → C" in tekst, tekst
    assert "Nyt løb" not in tekst and "fjernet" not in tekst


def test_season_lines_taaler_ugyldige_races():
    """QA 9: pipelinen kalder summarize_for_data UDEN validate, saa et
    haandskrevet forslag med races som strenge naaede hertil og kastede."""
    plan = _ss_plan()
    ud = proposals._season_lines(
        plan, [{"action": "set_season", "programId": "p1", "races": ["Hegnet Half"]}])
    assert any("Hegnet Half" in x for x in ud), ud


def test_season_lines_melder_nyt_fasenavn():
    plan = _ss_plan()
    tekst = " | ".join(proposals._season_lines(
        plan, [{"action": "set_season", "programId": "p1", "phases": _SS_FASER}]))
    assert "uger får nyt fasenavn" in tekst, tekst


def test_flet_summary_gentager_ikke_forfatterens_linje():
    """QA 16: de udledte linjer lagdes oven paa prop['summary']."""
    assert proposals._flet_summary(["Nyt løb: X"], ["Nyt løb: X", "Andet"]) == \
        ["Nyt løb: X", "Andet"]


# ── set_race (17/12-2026) ───────────────────────────────────────────────────
# TdS stod som registered=false med noten "Tjek 20/9", selv om Kennet tilmeldte
# sig 27/10. Der fandtes ingen vej til at rette et loebsfelt via forslag.

def _plan_med_loeb():
    return {"programs": {"p1": {"id": "p1", "start": "2027-01-04", "end": "2027-12-31",
                                "totalWeeks": 10, "weeks": [],
                                "races": [{"name": "A-loeb", "date": "2027-08-28",
                                           "priority": "A", "registered": False}]}},
            "athletes": {"kennet": {"days": []}}}


def test_set_race_retter_felt_paa_rigtig_dato():
    sim = _plan_med_loeb()
    r = proposals._apply_race(sim, {"action": "set_race", "programId": "p1",
                                    "date": "2027-08-28",
                                    "race": {"registered": True, "registeredDate": "2026-10-27"}})
    assert r["registered"] is True and r["registeredDate"] == "2026-10-27"
    assert r["name"] == "A-loeb" and r["date"] == "2027-08-28"   # noeglen roeres ikke


def test_set_race_none_fjerner_feltet():
    sim = _plan_med_loeb()
    sim["programs"]["p1"]["races"][0]["registrationOpens"] = "2026-09"
    r = proposals._apply_race(sim, {"action": "set_race", "programId": "p1",
                                    "date": "2027-08-28", "race": {"registrationOpens": None}})
    assert "registrationOpens" not in r


def test_set_race_ukendt_dato_fejler():
    with pytest.raises(ValueError, match="intet loeb"):
        proposals._apply_race(_plan_med_loeb(), {"action": "set_race", "programId": "p1",
                                                 "date": "2027-01-01", "race": {"priority": "B"}})
