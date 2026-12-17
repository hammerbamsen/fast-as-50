# -*- coding: utf-8 -*-
"""Tests for ftp_detect.py — FTP-test-detektion (17/12-2026)."""
from datetime import date

from . import ftp_detect as fd

PLAN = {"athletes": {"kennet": {"zones": {"ftpW": 257}, "days": [
    {"date": "2027-02-16", "entries": [
        {"libraryId": "test_ftp20", "workout": {"name": "FaF 0 Test - FTP 20 min", "type": "Ride"}}]},
    {"date": "2027-02-17", "entries": [
        {"libraryId": "z2_rolig_60", "workout": {"name": "FaF 1 Z2 - Rolig 60", "type": "Ride"}}]},
]}}}
IDAG = date(2027, 2, 18)


def test_finder_test_og_regner_ftp_som_95_pct():
    f = fd.find_test(PLAN, [{"date": "2027-02-16", "type": "VirtualRide", "icu_pm_p20": 280}], today=IDAG)
    assert f["ny_ftp"] == 266          # 280 * 0,95 = 266
    assert f["gammel_ftp"] == 257 and f["aendring"] == 9


def test_uden_watt_felt_meldes_men_regnes_ikke():
    f = fd.find_test(PLAN, [{"date": "2027-02-16", "type": "Ride"}], today=IDAG)
    assert f["watt20"] is None and f["ny_ftp"] is None
    assert fd.byg_forslag(f) is None   # intet forslag uden et tal


def test_ingen_test_paa_dagen_giver_none():
    assert fd.find_test(PLAN, [{"date": "2027-02-17", "type": "Ride", "icu_pm_p20": 280}], today=IDAG) is None


def test_for_gammel_test_er_uden_for_vinduet():
    assert fd.find_test(PLAN, [{"date": "2027-02-16", "type": "Ride", "icu_pm_p20": 280}],
                        today=date(2027, 3, 20)) is None


def test_lille_aendring_giver_intet_forslag():
    f = fd.find_test(PLAN, [{"date": "2027-02-16", "type": "Ride", "icu_pm_p20": 271}], today=IDAG)
    assert f["ny_ftp"] == 257 and f["aendring"] == 0
    assert fd.byg_forslag(f) is None


def test_forslaget_er_pending_og_skriver_ikke_selv():
    f = fd.find_test(PLAN, [{"date": "2027-02-16", "type": "Ride", "icu_pm_p20": 240}], today=IDAG)
    p = fd.byg_forslag(f)
    assert p["status"] == "pending"
    assert p["changes"] == [{"action": "set_zones", "athlete": "kennet", "ftpW": 228,
                             "effectiveFrom": "2027-02-16", "source": "FTP-test 2027-02-16 (auto)"}]
    assert PLAN["athletes"]["kennet"]["zones"]["ftpW"] == 257   # planen er uroert
