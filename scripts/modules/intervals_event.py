"""Ren logik til at oprette planlagte pas i Intervals fra plan-edit (apply_edit).

Baggrund (8/11-2026): Intervals udleder varighed af description-teksten, når den
kan. For svøm læses "400m" som 400 minutter (1200 min for et 45-min pas), og for
styrke summeres kun de linjer der har en tid (31 min i stedet for 45). Derfor
sendes planens moving_time og load efter oprettelsen med en PUT, når Intervals'
tal afviger.

ENESTE KILDE til load-faktorerne (17/12-2026). Tabellen laa foer ogsaa i
build_workouts.py, og de to naaede at glide fra hinanden: _LOAD_IF2 blev
kalibreret dér, mens plan-edit blev ved med at skrive de gamle tal tilbage —
skidage fik 135 TSS i stedet for 36 og styrke 17 i stedet for 12.
build_workouts.py importerer nu herfra. Kalibrering mod Kennets faktiske
Intervals-load, 90 dage: svoem 3 pas -> ca. 20 (var 50), styrke 25 pas ->
ca. 28 (var 40), Z2-loeb 5 pas -> median 62 (var 55). Ride 0,45 bekraeftet.
AlpineSki 0,12 er et skoen UDEN maalinger. BackcountrySki hoejet 0,18 -> 0,20
17/12-2026 (Kennets valg): midten af hans egne bjergvandringer, der ligger
paa 18-23 TSS/time. Off-piste med stigninger er samme slags arbejde.

Rekalibreret 2/1-2027 mod 90 dage (130 pas): Walk 0,12 -> 0,08 (42 pas, median
7,9 TSS/time, spredning 4,3-13,8 — samme slags gaatur hver gang). VirtualRide
0,449 paa 20 pas, styrke 0,288 paa 29 pas, loeb 0,586 paa 5, vandring 0,160 paa
13, svoem 0,174 paa 3: alle inden for 15 %, uaendrede. Ride maalte 0,206 paa 16
pas (-54 %) og er BEVIDST ikke rettet: de 16 er bytransport og ferieture uden
effektmaaler, mens planens Ride-pas er struktureret lejretraening (Sa Calobra,
Stelvio-watt). Se CHANGES-2027-01-02-loadfaktorer.md.
"""

_LOAD_IF2 = {"Ride": 0.45, "VirtualRide": 0.45, "Run": 0.62, "Swim": 0.20,
             "OpenWaterSwim": 0.20, "WeightTraining": 0.28, "Hike": 0.18, "Walk": 0.08,
             "AlpineSki": 0.12, "BackcountrySki": 0.20, "NordicSki": 0.30}


def estimate_load(wo: dict) -> int:
    hours = (wo.get("moving_time") or 3600) / 3600.0
    return max(round(hours * _LOAD_IF2.get(wo.get("type"), 0.45) * 100), 1)


def build_payload(day_iso: str, wo: dict) -> dict:
    p = {
        "start_date_local": f"{day_iso}T06:00:00",
        "category": "WORKOUT",
        "type": wo.get("type") or "Workout",
        "name": wo["name"],
        "moving_time": wo.get("moving_time", 0),
        "description": wo.get("description", ""),
        "external_id": f"fas50-{day_iso}-{(wo.get('type') or 'workout').lower()}",
    }
    if wo.get("workout_doc"):
        p["workout_doc"] = wo["workout_doc"]
    return p


def corrections(created: dict, wo: dict) -> dict:
    """Felter der skal PUT'es efter oprettelsen. Tom dict = intet at rette."""
    fix = {}
    planned = wo.get("moving_time") or 0
    if planned and abs((created.get("moving_time") or 0) - planned) > 60:
        fix["moving_time"] = planned
    if not created.get("icu_training_load") or "moving_time" in fix:
        load = wo.get("load")
        if not isinstance(load, (int, float)) or load <= 0:
            load = estimate_load(wo)
        if created.get("icu_training_load") and "moving_time" in fix \
                and wo.get("type") in ("Ride", "VirtualRide", "Run"):
            load = created["icu_training_load"]  # Intervals' TSS fra trin er bedre
        fix["icu_training_load"] = load
    return fix
