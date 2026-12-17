# 17/12-2026 (7) — off-piste-faktor 0,20 og FTP-test som VO2-stimulus

Begge efter Kennets valg.

## Ændringer pr. fil

### `scripts/modules/intervals_event.py`
- `_LOAD_IF2["BackcountsrySki"]` 0,18 → 0,20. Midten af Kennets egne
  bjergvandringer, der ligger på 18-23 TSS/time; off-piste med stigninger er
  samme slags arbejde. En 5-timers dag går fra 90 til 100 TSS.
  `AlpineSki` 0,12 og `NordicSki` 0,30 urørt.

### `scripts/modules/friel.py`
- `VO2_MARKERS` udvidet med "ftp-test", "test - ftp", "test – ftp".
  En 20-minutters FTP-test er et maksimalt pas og opfylder build-ugens
  VO2-krav. Uden den stod uge 24 permanent med `vo2_missing`, efter at testen
  erstattede VO2 5×3 den 16/2.

### `scripts/modules/test_intervals_event.py`
- Den låste tabel og ski-testen opdateret til 0,20 (100 TSS for 5 t).

## Test
- (a) pytest → 839 passed, 1 skipped. (b) schemas → OK. (c) sw.js → OK.
- (d) index.html inline-scripts → OK.
- Efterprøvet: `friel._is_vo2({"name": "FaF 0 Test - FTP 20 min"})` → True,
  `"FaF 1 Z2 - Grundtur 80"` → False.

## Fund undervejs — ikke rettet her
`race_tsb`-advarslen (TSB +1,6 på TdS-dagen 28/8) er IKKE en taper-fejl.
`data/plan.json` har ingen dage efter 2027-04-04, og `project_fitness` fordeler
ugens TSS på ugens træningsdage — nul dage giver nul TSS. CTL forfalder derfor
fra 54 (4/4) til 1,6 (28/8) i projektionen. Seks forskellige sæt taper-mål
(500/390/200 ned til 360/230/110) gav alle TSB +1,6 på racedagen. Advarslen
forsvinder først når april-august har dage. Samme forbehold gælder de to
`ctl_ramp`-advarsler og alle ugemål fra uge 31 og frem.
