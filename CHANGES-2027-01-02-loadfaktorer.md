# 2/1-2027 — månedlig kalibrering af `_LOAD_IF2`

Kørt mod Kennets faktiske Intervals-load, 90 dage (2/10-2026 → 1/1-2027, 130 pas).
Metode: median af `tss / (duration_min/60)` pr. disciplin. Rettes kun ved afvigelse
over 15 % OG mindst 5 pas bag tallet.

## Målt

| Disciplin | Pas | Median TSS/time | Målt faktor | Tabellen | Afvigelse | Handling |
|---|---|---|---|---|---|---|
| Walk | 42 | 7,9 | 0,079 | 0,12 | −34 % | **rettet → 0,08** |
| WeightTraining | 29 | 28,8 | 0,288 | 0,28 | +3 % | uændret |
| VirtualRide | 20 | 44,9 | 0,449 | 0,45 | −0,1 % | uændret |
| Ride | 16 | 20,6 | 0,206 | 0,45 | −54 % | **ikke rettet, se nedenfor** |
| Hike | 13 | 16,0 | 0,160 | 0,18 | −11 % | uændret |
| Run | 5 | 58,6 | 0,586 | 0,62 | −6 % | uændret |
| Swim | 3 | 17,4 | 0,174 | 0,20 | −13 % | uændret (og for tyndt) |
| VirtualRun | 2 | 67,0 | 0,670 | *mangler* | — | for tyndt, se åbne punkter |
| AlpineSki / BackcountrySki / NordicSki | 0 | — | — | 0,12 / 0,20 / 0,30 | — | ingen målinger endnu |

## Ændringer pr. fil

### `scripts/modules/intervals_event.py`
- `_LOAD_IF2["Walk"]` 0,12 → 0,08. 42 pas, median 7,9 TSS/time, spredning
  4,3–13,8. Det er den samme gåtur hver gang (Gentofte Gang, 50–145 min), så
  grundlaget er homogent og tæt. Det gamle tal gav en time gang 12 TSS mod
  faktisk 8.
- Docstring udvidet med rekalibreringen og med hvorfor Ride står urørt.

### `scripts/modules/test_intervals_event.py`
- `test_load_if2_vaerdier_er_laaste` opdateret til Walk 0,08. Docstring nævner
  nu begge kalibreringsdatoer.

## Hvorfor Ride IKKE blev rettet

Den mekaniske regel siger ret: 16 pas, −54 %. Jeg lader den stå alligevel, fordi
de målte pas ikke er den slags pas tabellen skal forudsige.

- De 16 Ride-pas er ti bytransporter i Gentofte (16–63 min, 2–23 TSS) og seks
  rolige ferieture på Mallorca i oktober (73–189 min, 28–33 TSS).
- Planens 129 fremtidige Ride-pas er struktureret lejretræning: "Cykel Sa Calobra
  PR-forsøg", "Cykel Stelvio-watt stigninger Mallorca", "Cykel Z2 120 min".
- Tallene er desuden internt inkonsistente: en udendørstur på 73 min med puls 145
  fik 31 TSS, mens et indendørspas på 78 min med puls 138 fik 57. Samme arbejde
  kan ikke give halvdelen. FTP er indendørs-målt (CLAUDE.md, regel 4), og alt
  tyder på at udendørsturene mangler effektmåler, så Intervals' TSS dér er et
  svagere estimat — ikke en lavere belastning.

Sættes Ride til 0,21, halveres målet for hver Mallorca-lejreuge. Det er en
beslutning om data, ikke om kode, og den er Kennets. **Beslutningspunkt:** enten
(a) måle en struktureret udendørstur med effektmåler og kalibrere på den, eller
(b) splitte `Ride` i transport og træning i planen. Indtil da: 0,45.

## Ugemål
Uændrede. `Walk` og `Hike` findes ikke som pas i planen fremadrettet (0 hos både
Kennet og Eva), så `estimate_load` giver præcis samme tal for hvert planlagt pas
som før. Intet ugemål flytter sig, og der er derfor ikke lavet noget forslag.

## Test
- (a) pytest → 868 passed, 2 skipped. (b) `schemas/validate.py` → OK.
- (c) `node --check sw.js` → OK. (d) index.html inline-scripts → 3/3 OK.
- `estimate_load` efterprøvet: Walk 60 min → 8 (var 12), Walk 120 min → 16 (var 24).
  Ride 120 min → 90 uændret, styrke 25 min → 12 uændret.

## Ikke verificeret
- Om udendørsturene faktisk mangler effektmåler. Det er en slutning fra puls mod
  TSS, ikke aflæst i Intervals' rådata.
- `VirtualRun` står ikke i `_LOAD_IF2` og falder tilbage på default 0,45, mens de
  to målte pas ligger på 0,67. To pas er for tyndt til at rette, men fallback'et
  undervurderer indendørsløb med en tredjedel. Tages op ved næste kalibrering,
  eller tidligere hvis der kommer flere indendørsløb.
