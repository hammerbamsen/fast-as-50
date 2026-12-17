# 17/12-2026 (11) — FTP-test opdages nu af pipelinen

Kennets valg: byg det ind i pipelinen i stedet for en påmindelse.

Problemet: `set_zones` fandtes kun som edit_apply-action, så nye zoner blev skrevet
hvis og kun hvis Kennet selv huskede at dispatche den efter en test. Med testen
16/2 og lejre i marts, april og maj er en glemt test fem måneder på et forkert
FTP-tal — og alle watt-zoner, alle kælderpas og hele projektionen hænger på det.

## Ændringer pr. fil

### `scripts/modules/ftp_detect.py` (ny)
- `find_test(plan, activities, athlete, today)`: leder 14 dage tilbage efter en
  dag hvor planen har et `test_ftp20`-pas, og matcher den mod en faktisk
  Ride/VirtualRide samme dato.
- 20-min-effekten læses fra det første felt der findes af `icu_pm_p20`,
  `best_20min_power`, `best_20m_power`, `icu_best_20min_power`, `p20`,
  `icu_weighted_avg_watts`. Findes ingen af dem, meldes testen som opdaget
  **uden** et tal — modulet gætter ikke.
- FTP = 20-min snit × 0,95, protokollen fra `bike_library` (`test_ftp20`).
- `byg_forslag(fund)`: forslag med status `pending` og én `set_zones`-ændring.
  Ændringer under 3 W giver intet forslag — det er støj, ikke en ny FTP.

### `scripts/modules/proposals.py`
- Ny action `set_zones` med `_apply_zones()`, der kalder `zones.set_zones()` og
  skriver en post i `ftpHistory`. Samme logik som edit_apply's action, men nu
  tilgængelig gennem et forslag, så et menneske godkender inden zonerne skifter.
- Validering: `ftpW` skal ligge i 100-500 W, og mindst ét af `ftpW` /
  `thresholdSec` skal være sat.

### `schemas/proposal.schema.json`
- `setZones` tilføjet til `$defs` og `changes.items.oneOf`.

### `scripts/update_kpi.py`
- Kalder `ftp_detect` efter samme mønster som `ctl_recalib`: ikke-blokkerende,
  skriver et pending forslag, aldrig zoner direkte. Kan 20-min-effekten ikke
  læses, lægges en advarsel i `data.warnings` i stedet.

### `scripts/modules/test_ftp_detect.py` (ny, seks tests)
- 95 %-protokollen, manglende watt-felt, forkert dato, test uden for vinduet,
  for lille ændring, og at forslaget er `pending` og lader planen være urørt.

### `scripts/modules/test_plan_tab.py`
- `assert len(t["sessions"]) < len(t["weeks"])` faldt i dag, da hele tds-2027 fik
  dage: 56 == 56. Assertionen antog, at nogle uger stadig var uskrevne.
  Asserterer nu reglen — der er sessions for præcis de uger der har dage.
  **Jeg vurderede i CHANGES (9), at de resterende assertions var forankret i
  frosne uger og kunne stå. Det var forkert for lige denne.**

## Test
- (a) pytest → 855 passed, 2 skipped. (b) schemas → OK. (c) sw.js → OK. (d) index.html → OK.
- `update_kpi.py` parser rent (ast.parse). Selve grenen er ikke kørt mod live
  Intervals — den kører første gang til den daglige kørsel.

## Ikke verificeret
- Hvilket feltnavn Intervals faktisk bruger til 20-min-effekten på Kennets konto.
  Derfor prøves seks kandidater, og uden et tal melder modulet testen i stedet
  for at gætte. Første rigtige prøve er FTP-testen 16/2-2027.
