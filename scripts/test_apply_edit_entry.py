# -*- coding: utf-8 -*-
"""Tests af orkestratoren scripts/apply_edit.py (ikke modulet edit_apply).

Baggrund 28/11-2026: en dublet-dispatch af forslaget 2026-11-28-hegnet-c-loeb
(allerede accepteret kl. 12:53) faeldte plan-edit kl. 12:58 med rc=1. Kennet saa
en roed alarm i systemkortet for en anmodning der bare var overfloedig, og
klienten fik intet svar at polle.
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


class _StubMeta(type):
    """Taaler attributopslag paa klassen selv (WD_ALIGN_VERTICAL.CENTER)."""
    def __getattr__(cls, name):
        return _Stub()


class _Stub(metaclass=_StubMeta):
    """Taaler kald og attributopslag: RGBColor(0x59, 0x18, 0x2A), Pt(11), ..."""
    def __init__(self, *a, **kw):
        pass

    def __getattr__(self, name):
        return _Stub()

    def __call__(self, *a, **kw):
        return _Stub()


def _stub_docx_if_missing():
    """CI installerer ikke python-docx (kun pytest/requests/pywebpush/jsonschema).

    apply_edit.py importerer word_master, som importerer docx paa modulniveau og
    bygger farvekonstanter med RGBColor() med det samme. Testen roerer aldrig
    Word-generering, saa stubs er nok — og bedre end at skippe testen, for saa
    ville den aldrig koere i CI.
    """
    if "docx" in sys.modules:
        return                      # allerede stubbet af en tidligere test
    try:
        if importlib.util.find_spec("docx") is not None:
            return                  # den rigtige pakke findes (lokalt)
    except (ImportError, ValueError):
        pass
    import types
    from importlib.machinery import ModuleSpec

    def _mod(name):
        m = types.ModuleType(name)
        m.__spec__ = ModuleSpec(name, None)   # ellers kaster find_spec i naeste test
        return m

    docx, shared = _mod("docx"), _mod("docx.shared")
    enum, table = _mod("docx.enum"), _mod("docx.enum.table")
    docx.Document = _Stub
    shared.Pt = shared.Cm = shared.RGBColor = _Stub
    table.WD_ALIGN_VERTICAL = table.WD_TABLE_ALIGNMENT = _Stub
    docx.shared, docx.enum, enum.table = shared, enum, table
    sys.modules.update({"docx": docx, "docx.shared": shared,
                        "docx.enum": enum, "docx.enum.table": table})


def _load_module():
    """apply_edit.py laeser secrets paa modul-niveau, saa env saettes foerst."""
    _stub_docx_if_missing()
    os.environ.setdefault("GITHUB_TOKEN", "test-token")
    os.environ.setdefault("GITHUB_REPOSITORY", "hammerbamsen/fast-as-50")
    os.environ.setdefault("INTERVALS_API_KEY", "test-key")
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "faf_apply_edit_entry", ROOT / "scripts" / "apply_edit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(monkeypatch, raiser):
    mod = _load_module()
    written = {}
    monkeypatch.setattr(mod, "gh_get", lambda path, ref=None: ("sha123", "{}"))
    monkeypatch.setattr(mod, "write_result",
                        lambda rid, payload: written.update({"rid": rid, **payload}))
    monkeypatch.setattr(mod.edit_apply, "apply_edit", raiser)
    monkeypatch.setenv("GH_EVENT_PAYLOAD", json.dumps({"client_payload": {
        "requestId": "rtest1",
        "action": "apply_proposal",
        "entryId": "proposal:2026-11-28-hegnet-c-loeb",
        "params": {},
        "athlete": "kennet",
    }}))
    return mod, written


def test_afgjort_forslag_giver_reject_ikke_crash(monkeypatch):
    def raiser(*a, **kw):
        raise ValueError("Forslag '2026-11-28-hegnet-c-loeb' er allerede afgjort (accepted)")

    mod, written = _run(monkeypatch, raiser)
    mod.main()   # maa ikke kaste: koerslen skal blive groen

    assert written["rid"] == "rtest1"
    assert written["status"] == "reject"
    assert written["action"] == "apply_proposal"
    assert "allerede afgjort" in written["gate"]["msg"]
    assert written["gate"]["flags"] == []      # klienten forventer objekter, ikke strenge
    assert written["dates_changed"] == []
    assert "plan_commit" not in written        # planen maa ikke vaere roert


def test_aegte_kodefejl_faelder_stadig_koerslen(monkeypatch):
    def raiser(*a, **kw):
        raise KeyError("status")

    mod, written = _run(monkeypatch, raiser)
    with pytest.raises(KeyError):
        mod.main()
    assert written == {}


# -- Dashboard-opdatering efter planændring (23/12-2026) --

def _koer_med_resultat(monkeypatch, status, action="strength_log"):
    """Kør main() med et givet gate-resultat. Returnerer rækkefølgen af skridt."""
    mod = _load_module()
    skridt = []
    gate = {"status": status, "flags": [], "msg": "test"}
    monkeypatch.setattr(mod, "gh_get", lambda path, ref=None: ("sha123", "{}"))
    monkeypatch.setattr(mod, "gh_put", lambda *a, **k: "c0ffee1234")
    monkeypatch.setattr(mod, "write_result", lambda rid, p: skridt.append("result"))
    monkeypatch.setattr(mod, "start_dashboard_update", lambda: skridt.append("dashboard"))
    monkeypatch.setattr(mod.edit_apply, "apply_edit", lambda *a, **k: {
        "status": status, "gate": gate, "dates_changed": [], "athlete": "kennet",
        "request_ts": "2030-01-01T00:00:00+00:00", "new_plan_raw": "{}"})
    monkeypatch.setenv("GH_EVENT_PAYLOAD", json.dumps({"client_payload": {
        "requestId": "r1", "action": action, "entryId": "log:2030-01-01"}}))
    mod.main()
    return skridt


def test_gemt_aendring_starter_dashboard_efter_resultatet(monkeypatch):
    assert _koer_med_resultat(monkeypatch, "ok") == ["result", "dashboard"]


@pytest.mark.parametrize("status", ["warn", "reject"])
def test_ikke_gemt_aendring_starter_ikke_dashboard(monkeypatch, status):
    assert _koer_med_resultat(monkeypatch, status) == ["result"]


def test_dashboard_start_kalder_update_kpi_og_taaler_fejl(monkeypatch):
    mod = _load_module()
    kald = []

    class _Svar:
        def raise_for_status(self):
            pass
    monkeypatch.setattr(mod.requests, "post", lambda url, **k: (kald.append((url, k["json"])), _Svar())[1])
    assert mod.start_dashboard_update() is True
    assert kald[0][0].endswith("/actions/workflows/update-kpi.yml/dispatches")
    assert kald[0][1] == {"ref": "main"}

    def _fejl(*a, **k):
        raise mod.requests.ConnectionError("nede")
    monkeypatch.setattr(mod.requests, "post", _fejl)
    assert mod.start_dashboard_update() is False


def test_workflows_med_apply_edit_maa_starte_dashboardet():
    """Uden `actions: write` giver dispatch 403, og dashboardet halter igen."""
    for navn in ("plan-edit.yml", "plan-inbox.yml"):
        assert "actions: write" in (ROOT / ".github" / "workflows" / navn).read_text(encoding="utf-8")
