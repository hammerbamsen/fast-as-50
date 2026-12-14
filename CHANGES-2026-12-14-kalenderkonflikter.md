# 14/12-2026 — To kalenderkonflikter fundet ved verifikation mod Outlook

## Fundene
1. Hegnet Half lå som pas 06:30–08:15, men løbet starter kl. 9 (Kennets
   eget kalenderpunkt 09:00–13:00). Tempobåndene var sat efter terræn;
   banen er Danmarks fladeste halvmarathon (13 højdemeter).
2. Bjergtempo 2×45 tor 21/1 lå 07:00–09:14 oven i mødet med Martin
   08:30–09:30.

## Ændringer
- `data/proposals/2026-12-14-kalenderkonflikter.json` (afløser
  `2026-12-14-hegnet-starttid.json`, som er slettet og aldrig blev kørt)
  - 7/3: `time {"Run": [8, 40]}` og nye tempobånd 4:38–4:45 / 4:32–4:40.
  - 21/1: svøm i stedet for bjergpas. 22/1: bjergtempo i stedet for svøm.
  - Uge 20's formål opdateret.

## Test
- `schemas/validate.py` OK · gate `--dry-run`: Godkendt, 3 datoer
- Ingen kode ændret

## Ikke verificeret
- Kun 4/1–23/1 og 7/3 er tjekket mod Outlook for konflikter med møder.
  Februar og resten af marts er ikke gennemgået dag for dag.
