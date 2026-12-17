# 17/12-2026 (3) — ski-faktorer

Kennets beslutning: de 13 skidage i Japan 25/1–6/2-2027 lægges ind som planlagte
pas, så CTL ikke falder på papiret, og så dashboardet kan måle om de bliver
registreret. Det kræver en load-faktor for ski.

## Ændringer pr. fil

### `scripts/build_workouts.py`
- `_LOAD_IF2` udvidet: `AlpineSki` 0,12, `BackcountrySki` 0,18, `NordicSki` 0,30.
- Alpint sat til samme faktor som gang, fordi en liftdag er lange pauser og korte
  nedfarter. **Der findes ingen målinger på Kennet** — faktoren er et konservativt
  skøn og skal efterses, når de første skidage ligger i Intervals.
- Langrend sat højere (0,30) end vandring, da det er kontinuerligt arbejde.
  Bruges ikke i planen i dag.

## Test
- (a) pytest → 831 passed, 1 skipped. (b) schemas/validate.py → OK.
- (c) node --check sw.js → OK. (d) index.html inline-scripts → OK.

## Ikke verificeret
- Om Intervals.icu accepterer event-typen `AlpineSki`. Afsløres i `sync_errors`
  ved næste plan-edit; sker der fejl, er faldback-typen `Hike` (0,18).
- Faktoren 0,12 hviler på nul målinger.
