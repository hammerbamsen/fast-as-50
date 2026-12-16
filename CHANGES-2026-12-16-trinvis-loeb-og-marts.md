# 16/12-2026 — trinvis op-/nedtrapning på løb + plan 8/3-4/4

Forslag: `data/proposals/2027-03-trinvis-loeb-og-marts.json` (36 × `set_day`).

## Baggrund
Kennet spurgte efter morgenens båndløb, hvorfor varm-op og cool-down kører ét fast
tempo, når cykelpassene rampes. Årsag: løbepassene lægger hele varm-op i Z1-bandet
(`>5:29/km`), altså ét åbent mål. På båndet skiftes hastigheden i hånden, så et
glidende mål ikke kan følges — derfor **trin**, ikke ægte ramp.

## Ændringer pr. fil
- `data/proposals/2027-03-trinvis-loeb-og-marts.json` (ny): 36 `set_day`.
  - 9 løbepas 26/12-5/3 får tre trin op (62-66 → 69-73 → 73-77 %pace) og tre trin ned
    (69-73 → 62-66 → 56-60 %pace) omkring uændret Z2-base. Varighed og `moving_time`
    uændret; trinnene ligger inde i passet, ikke oveni. Båndene udregnes af
    `thresholdSec` (256 s) med samme matematik som `build_workouts._pace_text` —
    ingen hårdkodede pace-strenge.
  - 8/3-4/4 bygget efter ugemetadataens eget `purpose`/`quota`: uge 27 nedtrapning før
    lejr (1 moderat, 0 hårde), uge 28 Mallorca-lejr 18,5 t med Sa Calobra-benchmark
    tir 16/3 som eneste hårde, uge 29 efterlejr-R&R med FTP-test fre 26/3 (urørt) og
    3 t let søndag, uge 30 Build 1 med tærskel 2×20 tir og 2×45 bjergtempo søn.
- `CHANGES-2026-12-16-trinvis-loeb-og-marts.md` (denne fil).

Ingen kodeændringer.

## Hvorfor ugen bygges helt til 4/4
Kennet bad om marts. Første forsøg stoppede på ugen 29.-31/3 og blev afvist af gaten:
`tsb_floor HARD — TSB -37.0 i uge 13 under gulv -30`. Årsagen er ikke belastningen,
men `project_fitness`: ugens `tssTarget` fordeles **jævnt på de dage der har et pas**.
Tre planlagte dage i uge 30 gav 520/3 = 173 TSS pr. dag. Med hele ugen bygget bliver
det 520/6 ≈ 87, og flaget forsvinder. Samme mekanik betyder, at lejrens faktiske
volumen (afprøvet 13-18,5 t) **ikke** påvirker projektionen — kun ugens `tssTarget`
og antallet af dage med pas gør. Værd at kende, før man forsøger at løse et TSB-flag
ved at skære i passene.

## Test
- `python3 -m pytest scripts/modules/ scripts/test_*.py -q` → 826 passed, 1 skipped
- `python3 schemas/validate.py` → alle OK, inkl. det nye forslag
- `node --check sw.js` → OK
- `event_structure.check_event()` på alle 36 dages workouts → 0 problemer
- `bike_library.check_week()` KU 10/12/13 → `[]`. Hårde: FTP-test 26/3, tærskel 2×20
  30/3, VO2 10×1 2/4 — mindst 72 t imellem. KU 11 har ingen libraryId (lejren er ude).
- Lokal gate-simulering (samme seed som edit_apply, `data.json.fitnessLive`
  ctl 33,5 / atl 52,1 pr. 16/12) → ingen HARD-flag. To WARN:
  `ctl_ramp +7,3 i uge 11 (blødt loft 5)` og `race_tsb 1,7 på TdS-dagen`.

## Ikke verificeret
- Om Intervals bygger trinnene som forventet ses først efter synk; gelænderet fanger
  trinløse events i næste `update-kpi`.
- WARN'en `ctl_ramp +7,3` i lejruge 28 er planens egne tal (ctlTarget 66, tssTarget 680)
  målt mod en aktuel CTL på 33,5. Den er ikke løst her — lejrens mål bør genbesøges,
  når CTL er kendt tættere på marts.
- Ni events i Intervals blev 16/12 rettet direkte med prosa-beskrivelser uden om
  plan.json. Dette forslag overskriver dem ved synk. Reglen er samtidig fastslået:
  planændringer går altid via plan.json først, aldrig direkte i Intervals eller Outlook.
