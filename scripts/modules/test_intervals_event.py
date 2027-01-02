from modules import intervals_event as ie

SWIM = {"name": "Svøm 1500m", "type": "Swim", "moving_time": 2700,
        "description": "- 400m varm-op Z1 8m freeride", "workout_doc": {"steps": []}}
STYRKE = {"name": "Styrke A", "type": "WeightTraining", "moving_time": 2700, "description": "3x\n- x 1m"}
RIDE = {"name": "Tær 2x20", "type": "Ride", "moving_time": 4740, "description": "- a 20m 95%"}


def test_svoem_1200_min_rettes_til_45():
    fix = ie.corrections({"moving_time": 72000, "icu_training_load": None}, SWIM)
    # Selve load-tallet foelger _LOAD_IF2 og flytter sig ved kalibrering (17/12-2026).
    # Assertér reglen: varigheden rettes, og load saettes til modulets eget estimat.
    assert fix["moving_time"] == 2700
    assert fix["icu_training_load"] == ie.estimate_load(SWIM) > 0


def test_styrke_31_min_rettes_og_faar_load():
    fix = ie.corrections({"moving_time": 1860}, STYRKE)
    assert fix["moving_time"] == 2700
    assert fix["icu_training_load"] == ie.estimate_load(STYRKE) > 0


def test_cykel_med_korrekt_tid_og_tss_roeres_ikke():
    assert ie.corrections({"moving_time": 4740, "icu_training_load": 92}, RIDE) == {}


def test_planens_load_bruges_hvis_angivet():
    wo = dict(STYRKE, load=25)
    assert ie.corrections({"moving_time": 2700}, wo) == {"icu_training_load": 25}


def test_payload_har_external_id_og_workout_doc():
    p = ie.build_payload("2026-11-19", SWIM)
    assert p["external_id"] == "fas50-2026-11-19-swim"
    assert p["workout_doc"] == {"steps": []} and p["moving_time"] == 2700
    assert "workout_doc" not in ie.build_payload("2026-11-19", STYRKE)


# ── Load-tabellen: enkeltkilde og laaste vaerdier (17/12-2026) ───────────────
# Tabellen laa baade her og i build_workouts.py og gled fra hinanden: plan-edit
# skrev gamle tal tilbage oven i en re-synk. Disse to tests er vaernet.

def test_load_if2_vaerdier_er_laaste():
    """Kalibreret 17/12-2026, rekalibreret 2/1-2027 mod faktisk Intervals-load.
    Aendres et tal her,
    skal det vaere et bevidst valg med en ny kalibrering bag — ikke et uheld."""
    assert ie._LOAD_IF2 == {
        "Ride": 0.45, "VirtualRide": 0.45, "Run": 0.62, "Swim": 0.20,
        "OpenWaterSwim": 0.20, "WeightTraining": 0.28, "Hike": 0.18, "Walk": 0.08,
        "AlpineSki": 0.12, "BackcountrySki": 0.20, "NordicSki": 0.30,
    }


def test_build_workouts_har_ikke_sin_egen_load_tabel():
    """build_workouts.py skal IMPORTERE tabellen, ikke definere den igen."""
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "build_workouts.py").read_text(encoding="utf-8")
    assert "_LOAD_IF2 = {" not in src, "build_workouts.py har faaet sin egen _LOAD_IF2 igen"
    assert "from modules.intervals_event import" in src
    assert "def estimate_load" not in src, "build_workouts.py har faaet sin egen estimate_load igen"


def test_ski_falder_ikke_tilbage_paa_cykelfaktoren():
    """En skidag uden kendt type ville ramme default 0,45 og give 3x for meget."""
    wo = {"name": "Off-piste ski Z2 5 t", "type": "BackcountrySki", "moving_time": 5 * 3600}
    assert ie.estimate_load(wo) == 100         # 5 t * 0,20 * 100
    assert ie.estimate_load(wo) < 5 * 0.45 * 100
