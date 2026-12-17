# 17/12-2026 (8) — 5-timers durability-pas til Build 1

Uge 35's formål (3.-9./5-2027) siger "LØRDAG 8/5 er ugens lange: 5 t med tærskel
sent i turen, 24 min Z4 efter 3 t". Biblioteket havde kun `dur_sent_i_turen` på
189 min. Passet mangler, for at april-maj-dagene kan skrives.

## Ændringer pr. fil

### `data/bike_library.json`
- Nyt pas `dur_sent_i_turen_5t` ("FaF 2 Dur - Kvalitet sent 3 x 8 (5 t)",
  kategori `durability`, load `haard`, `est_min` 300, erg true).
- Trin: varm-op 15 ramp 45→65, Z2 time 1-3 à 55 min (68/70/70 %),
  intervalblokken fra `dur_sent_i_turen` uændret (3 × 8 min + pause = 42 min),
  Z2 ud 63 min @66, cool-down 15 ramp 62→40. Summer til 300 min (asserteret).
- Intervalblokken er genbrugt direkte fra det korte pas, så watt-tallene er
  identiske — ingen nye effekttal opfundet, jf. CLAUDE.md regel 1.
- `meta.updated` → 2026-12-17.

### `workouts/zwift/` + README
- Genereret med `scripts/build_zwo.py` (30 workouts). Ikke håndredigeret.

## Test
- (a) pytest → 844 passed, 1 skipped. (b) schemas → OK. (c) sw.js → OK.
- (d) index.html inline-scripts → OK.
- Første forsøg summede til 292 min; afvigelsen blev fanget af en assertion i
  byggescriptet og rettet i Z2-ud-blokken, ikke i intervallerne.

## Ikke verificeret
- Om passet loader i Zwift — kræver at Kennet åbner filen.
