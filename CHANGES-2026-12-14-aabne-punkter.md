# 14/12-2026 — De åbne punkter fra QA lukket

## Kode
- `scripts/modules/ftp_track.py` — `history()` returnerer nu én post pr.
  dato (sidste vinder). 8/10-2026 stod to gange (284 W og 257 W), så
  FTP-kortet viste begge og delta mellem test og test blev forkert.
- `scripts/modules/body.py` — `strength_week()`: målet er antallet af
  styrkepas **planen** har lagt i ugen; `goals.strengthPerWeek` bruges kun
  når ugen ingen har. Ny `planned_strength_target()`.
- `scripts/update_kpi.py` — frekvenskortet får samme mål som
  styrkekortet i stedet for `GOALS['strengthPerWeek']`.
- `scripts/modules/test_body.py`, `test_ftp_track.py` — tre nye tests,
  `test_next_strength_day` skilt ud.

## Plan (forslag `2026-12-14-aabne-punkter`)
- Japan 25/1–5/2: hver skidag får besked om at registrere varighed og RPE
  i Intervals. CTL- og TSS-mål uændrede — de forudsætter registreringen.
- Mallorca: 7/1 trimmet 120 → 90 min, løbeturen 9/1 taget ud. Ugen går fra
  12,8 t til ca. 11,5 t efter 5,7 t i juleugen.
- Løbsugen 1.–7./3 bygget: styrke man, åbnere (løb 4×3 Z4) tir, styrke ons,
  fri tor, shakeout fre, fri lør, Hegnet Half søn. TSS-mål 510 → 275 og
  blockType BUILD → RACE.
- FTP-test lagt som rigtig dag fre 26/3. Lå før kun som tekst i uge 27's
  formål ("FTP-TEST tir"), så `ftp_track.next_test()` fandt ingen test.

## Test
- (a) `pytest` — 826 passed, 1 skipped
- (b) `schemas/validate.py` — OK
- (c) `node --check sw.js` — OK
- (d) index.html inline-scripts — uberørt
- Gate mod live plan.json: warn, ingen hard. Hegnet Half-advarslen
  (TSB +25) er væk; kun TdS 2027 (TSB +0,9) står tilbage, otte måneder ude.

## Ikke verificeret
- CTL-stigen i marts (58 → 59 → 66) er ikke rørt. Med race-ugen sat ned til
  275 TSS ligger målet for uge 26 over, hvad ugen reelt giver. Tages når
  marts bygges.
- TSB-simuleringen fordeler ugens `tssTarget` på de dage der har et pas —
  den ser ikke på hvor hårdt det enkelte pas er.
