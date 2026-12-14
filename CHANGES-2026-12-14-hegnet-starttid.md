# 14/12-2026 — Hegnet Half: starttid og tempo

## Problemet
Verifikation mod Outlook viste, at det planlagte pas lå 06:30–08:15, mens
løbet starter kl. 9 (Kennets eget kalenderpunkt 09:00–13:00). Tempobåndene
var desuden sat efter terræn; banen er Danmarks fladeste halvmarathon
(13 højdemeter).

## Ændringer pr. fil
- `data/proposals/2026-12-14-hegnet-starttid.json` — `set_day` 7/3 med
  `time: {"Run": [8, 40]}` (opvarmning 12 min rammer startskuddet) og nye
  tempobånd: 4:38–4:45/km de første 7 km, 4:32–4:40/km til 17 km.

## Test
- `schemas/validate.py` OK · gate `apply-offline --dry-run`: Godkendt
- Ingen kode ændret
