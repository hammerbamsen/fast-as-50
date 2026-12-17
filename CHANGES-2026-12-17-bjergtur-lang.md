# 17/12-2026 (5) — langt bjergpas til build-ugerne

KU13's ugetekst lovede "søndag 4,5-5 t med 2×45 bjergtempo", men indholdet var
`bjerg_tds_2x45` på 134 min. Biblioteket havde intet pas der matchede teksten:
længste bjergpas var 185 min (`bjerg_tds_racepace`, load `let`).

## Ændringer pr. fil

### `data/bike_library.json`
- Nyt pas `bjerg_tds_2x45_lang` ("FaF 6 Bjerg - TdS 2 x 45 lang 4,5 t", kategori
  `bjerg`, load `moderat`, `est_min` 270, erg true). Indsat efter `bjerg_tds_2x45`.
- Trin: varm-op 15 ramp 45→68, Z2 75 @66, STIGNING 1 45 @80 (kad. 74), nedkørsel
  10 @55 (kad. 95), STIGNING 2 45 @80 (kad. 74), Z2 ud 65 @64, cool-down 15 ramp
  62→40. Summer til 270 min (asserteret).
- Stigningerne ligger efter halvanden time, ikke i starten — bjergtempo med
  træthed i benene er det TdS kræver.
- `meta.updated` → 2026-12-17.

### `workouts/zwift/` + README
- Genereret med `scripts/build_zwo.py` (29 workouts). Ikke håndredigeret.

## Test
- (a) pytest → 836 passed, 1 skipped. (b) schemas/validate.py → OK.
- (c) node --check sw.js → OK. (d) index.html inline-scripts → OK.

## Ikke verificeret
- Om passet loader korrekt i Zwift — kræver at Kennet åbner filen.
