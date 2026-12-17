# 17/12-2026 — kalibrering efter QA af KU51–KU3

Baggrund: tærskelpasset 17/12 måtte køres med nedsat effekt (TSB −18, HRV 49→44,
hvilepuls 42→46, seks træningsdage i træk). QA af de kommende fem uger viste tre
problemer: ingen hviledage i KU51, KU53 og KU2, ugeplaner der oversteg deres egne
tssTarget, og CTL-mål sat 20 point over den faktiske CTL på 34,6.

Denne commit dækker kun kode og data. Selve planændringerne kører via forslag
`2026-12-17-qa-ku51-ku3` → `edit_apply`.

## Ændringer pr. fil

### `data/bike_library.json`
- Nyt pas `z2_langtur_3t` ("FaF 1 Z2 - Langtur 3 t", kategori `z2`, load `let`,
  `est_min` 180, `erg` true). Indsat efter `z2_langtur_4t`.
- Trinnene er `z2_langtur_4t` uden time 2's 55-minutters blok: varm-op 15 ramp
  45→62, Z2 45 @64, kadence 5 @68, Z2 55 @66, kadence 5 @68, Z2 40 @68 med
  kadence 74, cool-down 15 ramp 62→40. Summer til 180 min (asserteret i scriptet).
- `meta.updated` 2026-10-01 → 2026-12-17.
- Begrundelse: 17/1 lå som `z2_langtur_4t` (240 min). Længste indendørs tur de
  seneste seks uger er 105 min, så 240 min er et spring på 2,3×. Biblioteket havde
  intet trin mellem 130 og 240 min. Ingen watt-tal i eksisterende pas er rørt.

### `workouts/zwift/FaF_1_Z2_-_Langtur_3_t.zwo` (ny) + `workouts/zwift/README.md`
- Genereret med `python3 scripts/build_zwo.py` (28 workouts skrevet). Ikke
  håndredigeret.

### `scripts/modules/sessions.py`
- Planlagt TSS-estimat: styrke 40 → 28 TSS/time, svøm 55 → 20 TSS/time.
- Kalibreret mod Intervals-aktiviteter de seneste 90 dage:
  - Styrke, 25 pas: median ≈ 28 TSS/time (spredning 9–39).
  - Svøm, 3 pas: 15, 34 og 14 TSS/time → ≈ 20. **Tyndt grundlag** — tre pas.
    Bør efterses når der er 8–10 svømmepas i Intervals.
- Konsekvens: planlagt ugesum falder, så compliance-kortet sammenlignes mod tal
  der findes. Rører ikke CTL/ATL, som bygger på Intervals' egne load-tal.

### `scripts/modules/test_plan_tab.py`
- `test_build_plan_tab_window_spans_program_switch` låste "tds-2027 uge 30 har
  ingen dage". Uge 30 fik dage med Mallorca-forslaget 27/11-2026, så testen var
  rød før denne commit. Vælger nu en tom uge dynamisk og asserterer reglen
  (en tom uge har stadig `blockType` og ingen sessions), jf. CLAUDE.md.

## Test
- (a) `python3 -m pytest scripts/modules/ scripts/test_*.py -q` → 831 passed, 1 skipped.
- (b) `python3 schemas/validate.py` → alle OK.
- (c) `node --check sw.js` → OK.
- (d) index.html inline-scripts (3 blokke) → OK.
- `scripts/build_zwo.py` kørt, .zwo'en genereret fra JSON.

## Ikke verificeret
- Om `z2_langtur_3t` loader korrekt i Zwift — kræver at Kennet åbner filen.
- Svøm-faktoren 20 TSS/time hviler på tre pas.
