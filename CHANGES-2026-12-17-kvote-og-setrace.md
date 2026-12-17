# 17/12-2026 (9) — kvoten ser udendørspas, og løbsfelter kan rettes via forslag

To fund fra den uafhængige QA.

## Ændringer pr. fil

### `scripts/modules/bike_library.py`
- Ny `check_week_pairs(pairs, lib)` på `(etiket, load)`-par. `check_week(wids)`
  delegerer til den, så kaldere med rene id-lister er uændrede.
- Begrundelse: `week_library_ids()` samlede kun kendte kælderpas, så lejrugernes
  hårde pas var usynlige for kvotereglen — Sa Calobra PR-forsøget, bjergtempoet
  på Mallorca og Stelvio-watt-dagene passerede, selv om ugeteksten kaldte dem
  ugens hårde pas.
- `fedtoxidation`-tjekket slår nu kun op på kendte id'er, så et udendørsnavn
  ikke giver KeyError i `get()`.

### `scripts/modules/proposals.py`
- Ny `week_cycling_loads(plan, athlete, week_start_iso)`: `(etiket, load)` for
  ALLE cykelpas i ugen. Kendt kælderpas → `bike_library.load_of`, ellers
  `friel.entry_load`, der klassificerer på pasnavn.
- **Løbsdage tæller som ugens hårde pas.** Uden det blev Stelvio klassificeret
  moderat og sprang uge 39's kvote (haard 1, moderat 0).
- `check_weeks()` bruger nu `check_week_pairs(week_cycling_loads(...))`.
- Ny action `set_race` med `_apply_race()`: retter felter på ÉT løb, matchet på
  dato. `RACE_FIELDS` begrænser hvad der må sættes; dato og navn er nøglen.
  Baggrund: TdS stod som `registered: false` med noten "Tjek 20/9", selv om
  Kennet tilmeldte sig 27/10, og `plan.json` må ikke rettes ved commit.

### `schemas/proposal.schema.json`
- `setRace` tilføjet til `$defs` og til `changes.items.oneOf`.

### Tests (seks nye)
- `test_bike_library.py`: kvoten ser udendørspas, lovlig uge giver ingen
  advarsel, og `check_week` er uændret for rene id-lister.
- `test_proposals.py`: `set_race` retter felt på rigtig dato, `None` fjerner et
  felt, ukendt dato fejler.

## Efterprøvet mod den rigtige plan
Alle 27 uger fra KU51 til 13/6 holder kvoten, også med udendørspas talt med.
Uge 39 (Stelvio) gik fra at bryde moderat-kvoten til at holde, fordi løbet nu
tælles som ugens hårde pas.

## Test
- (a) pytest → 850 passed, 1 skipped. (b) schemas → OK. (c) sw.js → OK. (d) index.html → OK.

## Ikke rettet, og hvorfor
Den uafhængige QA foreslog også at gøre flere assertions i `test_plan_tab.py`
dynamiske (uge 5's FTP-test, kvoter, `races[0]["name"]`, antal uger). De er
forankret i tds-2027 uge 2-5, og `actualsThroughWeek` står på 11, så de uger er
frosne og kan ikke flytte sig via forslag. At gøre dem dynamiske ville gøre dem
indholdsløse — samme fejl som de to load-tests i CHANGES (2). Kun uge
30-assertionen kunne reelt flytte sig, og den blev rettet i CHANGES (1).
