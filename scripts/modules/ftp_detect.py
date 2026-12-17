# -*- coding: utf-8 -*-
"""
FTP-test-detektion — Fast as Fifty (17/12-2026).

Problemet: `set_zones` fandtes kun som edit_apply-action, saa nye zoner blev
skrevet, hvis og kun hvis Kennet selv huskede at dispatche den efter en test.
Glemte han det, koerte resten af blokken videre paa det gamle FTP-tal — og med
en test 16/2 og lejre i marts, april og maj er det fem maaneder paa et forkert
grundlag. Dette modul opdager en gennemfoert FTP-test i Intervals og skriver et
FORSLAG med den nye FTP. Mennesket godkender; modulet skriver aldrig zoner selv.

Protokollen staar i bike_library (test_ftp20): FTP = 20-min snit x 0,95.

Kaldes fra update_kpi.py efter samme moenster som ctl_recalib.
"""
from datetime import date, timedelta

PROTOKOL_FAKTOR = 0.95
TEST_LIBRARY_ID = "test_ftp20"
VINDUE_DAGE = 14          # hvor langt tilbage vi leder efter en gennemfoert test
MIN_AENDRING_W = 3        # under dette er forskellen stoej, ikke en ny FTP

# Intervals navngiver 20-min-effekten forskelligt afhaengigt af datakilde.
# Proeves i raekkefoelge; foerste traeffer vinder.
WATT_FELTER = ("icu_pm_p20", "best_20min_power", "best_20m_power",
               "icu_best_20min_power", "p20", "icu_weighted_avg_watts")


def _planlagte_testdage(plan, athlete="kennet", today=None):
    """Datoer i vinduet hvor planen har et test_ftp20-pas."""
    today = today or date.today()
    tidligst = today - timedelta(days=VINDUE_DAGE)
    ud = []
    for d in plan.get("athletes", {}).get(athlete, {}).get("days", []):
        try:
            dd = date.fromisoformat(d["date"])
        except (KeyError, ValueError):
            continue
        if not (tidligst <= dd <= today):
            continue
        for e in d.get("entries") or []:
            if e.get("libraryId") == TEST_LIBRARY_ID and e.get("workout"):
                ud.append(d["date"])
                break
    return sorted(ud)


def _watt_fra_aktivitet(act):
    """20-min-effekten fra en aktivitet, eller None hvis feltet ikke findes."""
    for f in WATT_FELTER:
        v = act.get(f)
        if isinstance(v, (int, float)) and v > 0:
            return float(v), f
    return None, None


def find_test(plan, activities, athlete="kennet", today=None):
    """Returnerer dict om en gennemfoert test, ellers None.

    {dato, watt20, felt, ny_ftp, gammel_ftp, aendring} — eller
    {dato, watt20: None} naar testen er koert, men effekten ikke kunne laeses.
    """
    dage = set(_planlagte_testdage(plan, athlete, today))
    if not dage:
        return None
    for act in activities or []:
        d = str(act.get("date") or act.get("start_date_local") or "")[:10]
        if d not in dage:
            continue
        if (act.get("type") or "") not in ("Ride", "VirtualRide"):
            continue
        w20, felt = _watt_fra_aktivitet(act)
        gammel = (plan.get("athletes", {}).get(athlete, {}).get("zones") or {}).get("ftpW")
        if w20 is None:
            return {"dato": d, "watt20": None, "felt": None,
                    "ny_ftp": None, "gammel_ftp": gammel, "aendring": None}
        ny = int(round(w20 * PROTOKOL_FAKTOR))
        return {"dato": d, "watt20": round(w20, 1), "felt": felt, "ny_ftp": ny,
                "gammel_ftp": gammel,
                "aendring": (ny - int(gammel)) if gammel else None}
    return None


def byg_forslag(fund, athlete="kennet"):
    """Forslag med set_zones. None naar der ikke er noget at foreslaa."""
    if not fund or not fund.get("ny_ftp"):
        return None
    if fund.get("aendring") is not None and abs(fund["aendring"]) < MIN_AENDRING_W:
        return None
    gammel, ny, d = fund.get("gammel_ftp"), fund["ny_ftp"], fund["dato"]
    retning = "op" if (fund.get("aendring") or 0) > 0 else "ned"
    return {
        "id": f"ftp-zoner-{d}",
        "createdAt": None,
        "createdBy": "ftp_detect",
        "title": f"Nye zoner efter FTP-test {d}: {gammel} W -> {ny} W",
        "note": ("Automatisk opdaget af ftp_detect.py. 20-min snit "
                 f"{fund['watt20']} W x 0,95 = {ny} W, laest fra feltet "
                 f"{fund['felt']!r}. Zonerne skrives foerst naar du godkender "
                 "dette forslag — intet er aendret endnu. Afviser du det, "
                 "bliver det gamle tal staaende, og hele blokken regner videre "
                 "paa det."),
        "summary": [f"FTP {gammel} W -> {ny} W ({retning} {abs(fund['aendring'])} W)"
                    if fund.get("aendring") is not None else f"FTP saettes til {ny} W",
                    "Alle watt-zoner genberegnes af zones.set_zones",
                    "ftpHistory faar en post med kilde 'FTP-test <dato>'"],
        "status": "pending",
        "changes": [{"action": "set_zones", "athlete": athlete, "ftpW": ny,
                     "effectiveFrom": d, "source": f"FTP-test {d} (auto)"}],
    }
