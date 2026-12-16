# 16/12-2026 — trinvis op-/nedtrapning på løb + plan 8.-31. marts

Forslag: `data/proposals/2027-03-trinvis-loeb-og-marts.json` (32 × `set_day`).

## Baggrund
Kennet spurgte efter morgenens båndløb, hvorfor varm-op og cool-down kører ét fast
tempo, når cykelpassene rampes. Svaret er, at `build_workouts.run_z2()` lægger hele
varm-op i Z1-bandet (`>5:29/km`), altså ét åbent mål. På båndet skiftes hastigheden
i hånden, så et glidende mål kan ikke følges — derfor **trin**, ikke ægte ramp.

## Ændringer pr. fil
- `data/proposals/2027-03-trinvis-loeb-og-marts.json` (ny): 32 `set_day`.
  - 9 løbepas 26/12-5/3 får tre trin op (62-66 → 69-73 → 73-77 %pace) og tre trin ned
    (69-73 → 62-66 → 56-60 %pace) omkring uændret Z2-base. Varighed og `moving_time`
    er uændret; trinnene ligger inde i passet, ikke oveni. Båndene udregnes af
    `thresholdSec` (256 s) med samme matematik som `build_workouts._pace_text` —
    ingen hårdkodede pace-strenge.
  - Marts 8.-31. bygget efter ugemetadataens eget `purpose`/`quota`:
    uge 27 nedtrapning før lejr (1 moderat, 0 hårde), uge 28 Mallorca-lejr 18,5 t med
    Sa Calobra-benchmark tir 16/3 som eneste hårde, uge 29 efterlejr-R&R med FTP-test
    fre 26/3 (urørt) og 3 t let søndag, uge 30 åbner Build 1 med tærskel 2×20 tir.
- `CHANGES-2026-12-16-trinvis-loeb-og-marts.md` (denne fil).

Ingen kodeændringer. `build_workouts.run_z2()` er urørt — funktionen kaldes ikke fra
pipelinen, så en ændring der ville ikke have rørt planen.

## Test
- `python3 -m pytest scripts/modules/ scripts/test_*.py -q` → 826 passed, 1 skipped
- `python3 schemas/validate.py` → alle OK, inkl. det nye forslag
- `node --check sw.js` → OK
- `event_structure.check_event()` på alle 32 dages workouts → 0 problemer
  (ingen PROSA_BESKRIVELSE, ingen INGEN_TRIN, ingen SPOEGELSES_POWER)
- `bike_library.check_week()` KU 10/12/13 → `[]` (KU 11 har ingen libraryId; lejren
  er udendørs). Mindst 72 t mellem hårde: Sa Calobra 16/3 → FTP-test 26/3 → 2×20 30/3.

## Ikke verificeret
- Om Intervals faktisk bygger trinnene som forventet kan først ses efter synk.
  Gelænderet fanger trinløse events i næste `update-kpi`-kørsel.
- Ni events i Intervals blev 16/12 rettet direkte med prosa-beskrivelser (uden om
  plan.json). Dette forslag overskriver dem ved synk. Kennet har samtidig fastslået
  reglen: planændringer går altid via plan.json først, aldrig direkte i Intervals.
