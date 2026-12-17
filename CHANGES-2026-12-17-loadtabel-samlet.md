# 17/12-2026 (4) — load-tabellen lå to steder og gled fra hinanden

Fundet da skidagene blev synket: de fik 135 TSS i stedet for 36, og styrkepassene
i Mallorca-lejren fik 17 i stedet for 12. Årsag: `_LOAD_IF2` fandtes i BÅDE
`scripts/build_workouts.py` og `scripts/modules/intervals_event.py`.
`build-workouts.yml` brugte den kalibrerede tabel, mens `plan-edit` (apply_edit →
intervals_event) blev ved med at skrive de gamle tal tilbage. Dubletten havde
endda en docstring der påstod "Samme load-estimat som build_workouts.estimate_load".

## Ændringer pr. fil

### `scripts/modules/intervals_event.py`
- `_LOAD_IF2` er nu ENESTE kilde: `Run` 0,62, `Swim`/`OpenWaterSwim` 0,20,
  `WeightTraining` 0,28, `AlpineSki` 0,12, `BackcountrySki` 0,18, `NordicSki` 0,30.
  `Ride`, `VirtualRide`, `Hike`, `Walk` urørt.
- Docstring skrevet om, så den siger hvad tabellen er, og hvorfor dubletten blev
  fjernet.

### `scripts/build_workouts.py`
- Egen `_LOAD_IF2` og `estimate_load` fjernet. Importerer nu
  `from modules.intervals_event import _LOAD_IF2, estimate_load`.

### `scripts/modules/test_intervals_event.py`
- To tests låste load-tallene (svøm 38, styrke 30) og blev røde ved kalibrering.
  Assarterer nu reglen: varigheden rettes, og load sættes til modulets eget
  estimat, som er større end 0.

## Konsekvens
Events oprettet FØR denne commit bærer stadig gamle tal. De 12 skidage og
styrkepassene 17/3 og 19/3 skal synkes om, før summerne stemmer.

## Test
- (a) pytest → 831 passed, 1 skipped. (b) schemas/validate.py → OK.
- (c) node --check sw.js → OK. (d) index.html inline-scripts → OK.
- `estimate_load` efterprøvet: AlpineSki 180 min → 36, styrke 25 min → 12,
  styrke 45 min → 21, svøm 45 min → 15, løb 45 min → 46, Ride 210 min → 158.

## Ikke verificeret
- Om der findes flere dubletter af pipeline-konstanter. Kun load-tabellen er tjekket.
