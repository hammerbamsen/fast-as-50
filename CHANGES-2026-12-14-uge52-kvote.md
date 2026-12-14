# 14/12-2026 — Uge 52: kvoten matchede ikke ugens pas

## Problemet
Uge 16 (KU52, jul) havde `quota {haard: 0, moderat: 1}`, men ugen har ét
hårdt pas (FaF 5 VO2 - 10 x 1, tir 22/12) og ingen moderate — søndagens
Lang Z2 2 t er `let`. Kvoten var forkert i begge felter, så Plan-fanen
målte forbruget mod et budget der ikke fandtes.

## Ændringer pr. fil
- `data/proposals/2026-12-14-uge52-kvote.json` — nyt forslag:
  `set_week_targets` uge 16, `quota {haard: 1, moderat: 0}`. Metadata
  spejles i `season2027.weeks`. Ingen dage berørt, ingen sync.
- `data/plan.json` ændres af `edit_apply`, ikke af dette commit.

## Test
- (b) `schemas/validate.py` — forslaget OK
- Gate (`modules.proposals apply-offline --dry-run`) — "Godkendt", 0 datoer
- (a), (c), (d) uberørte — ingen kode ændret

## Ikke verificeret
- Uge 51 har kvote `{haard: 1, moderat: 2}` mod faktisk 1 hård og 1
  moderat. Det er et loft med plads tilbage, ikke en fejl — ikke rørt.
