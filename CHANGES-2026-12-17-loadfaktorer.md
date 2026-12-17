# 17/12-2026 (2) — load-faktorer i build_workouts.py

Opfølgning på `CHANGES-2026-12-17-kalibrering.md`. Den rettelse ramte ved siden af:
jeg rettede fallback-estimatet i `scripts/modules/sessions.py`, men det tal der
faktisk lander på Intervals-eventet — og dermed i ugesummen og på compliance-kortet
— sættes i `estimate_load()` i `build_workouts.py` ud fra `_LOAD_IF2`.
`sessions.py`-grenen kører kun når eventet mangler `icu_training_load`, hvilket
disse events ikke gør. Begge steder er nu konsistente.

## Ændringer pr. fil

### `scripts/build_workouts.py`
- `_LOAD_IF2`: `Swim` 0,50 → 0,20, `OpenWaterSwim` 0,50 → 0,20,
  `WeightTraining` 0,40 → 0,28, `Run` 0,55 → 0,62. `Ride`, `VirtualRide`,
  `Hike` og `Walk` er urørt.
- Kalibreret mod Intervals-aktiviteter de seneste 90 dage:
  - Svøm, 3 pas: 15, 34 og 14 TSS/time → ca. 20. **Tyndt grundlag.**
  - Styrke, 25 pas: median ca. 28 TSS/time (spredning 9–39).
  - Z2-løb, 5 pas: 54, 59, 61, 67, 68 → median 62. Planen lå for lavt.
  - Ride bekræftet: Grundtur 80 planlagt 60, kørt 58.
- Virkning: svøm 45 min går fra 38 til 15 TSS, styrke 3 runder fra 30 til 21,
  styrke 2 runder fra 17 til 12, Z2-løb 45 min fra 41 til 47.
- Slår kun igennem på nyoprettede events. `delete_existing()` sletter og
  genopretter pr. dato, så en kørsel af `build-workouts.yml` med `week_only=0`
  opdaterer fremtidige uger.

## Konsekvens for ugemål
Ugesummerne falder med ca. 25–50 TSS i uger med svøm og tre styrkepas.
`tssTarget` for de berørte uger rettes i et separat forslag EFTER re-synken,
så mål og indhold måles på samme grundlag.

## Test
- (a) pytest → 831 passed, 1 skipped. (b) schemas/validate.py → OK.
- (c) node --check sw.js → OK. (d) index.html inline-scripts → OK.

## Ikke verificeret
- Svøm-faktoren hviler på tre pas; bør efterses ved 8–10 registrerede svømninger.
- Om Intervals selv beregner load for løbe-events med pace-steps. Dine
  løbe-events står på præcis 0,55 × timer × 100, så fallbacken bruges i dag.
