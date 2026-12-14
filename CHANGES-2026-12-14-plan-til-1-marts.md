# 14/12-2026 — Plan bygget 4/1–28/2 + QA-rettelser

## Baggrund
QA på 1/12–28/2 viste, at planen stoppede 3/1-2027: uge 18–25 havde
ugemål, formål og blockType, men ingen dage. Otte uger uden pas betyder
også ingen Intervals-events og ingen kalenderaftaler. Dertil seks
uoverensstemmelser (kvoter, blockType, styrkefrekvens, vægtmilepæl,
manglende Mallorca-tur, forældede `goals`).

## Ændringer pr. fil
- `data/proposals/2027-01-plan-til-1-marts.json` — nyt forslag, 71 changes:
  - 59 × `set_day`: 30/12, 2/1, 3/1 (uge 17) + alle dage 4/1–28/2.
  - 9 × `set_week_targets`: formål omskrevet for uge 17–25, kvoter sat til
    faktisk forbrug, uge 23 blockType BUILD → BASE.
  - `set_travel` (upsert): Mallorca-nytårsblok 2–8/1-2027.
  - `set_weight_plan`: rebaseline 74,4 kg / 22,4 % pr. 14/12 → 72,5 kg /
    21,5 % pr. 21/1. Gammelt mål krævede 0,72 kg/uge mod max 0,35.
  - `set_goals`: 68 kg / 16 % → 69,5 kg / 19 %.
- `data/plan.json` ændres af `edit_apply`, ikke af dette commit.

## Struktur
Early Base 1–6 og Late Base 1–2: lejruge på Mallorca (4 ture i Z1-2),
to hjemmeuger med ét hårdt pas og 4 t søndag, to Japan-skiuger uden
cykel og med styrke 2× på hotel, genstart på 70 % volumen, Late Base med
to hårde pas (VO2 tir, tærskel fre, 72 t imellem) og en aflastningsuge.
Styrke 3×/uge indtil februar, 2× på rejse — jf. beslutningen 3/11.
Alle kælderpas kommer fra `bike_library` via `libraryId`; Mallorca-turene
er udendørs Z2 bygget med `build_workouts.bike_z2` (ingen `libraryId`,
tæller derfor ikke i kvoten).

## Test
- (b) `schemas/validate.py` — forslaget OK
- Gate (`apply-offline --dry-run` mod live plan.json) — warn, ingen hard:
  16 min Z5 pr. VO2-pas (= Friels dosis, advarslen udløses ved ≥), og tre
  TSB-advarsler på løbsdage i marts, juni og august, som lå der i forvejen.
  Første udkast gav "2 VO2-pas i uge 7 (plan: 1)" — fredagens VO2 4×4 er
  derfor skiftet til tærskel 2×20.
- (a), (c), (d) uberørte — ingen kode ændret

## Ikke verificeret
- `ftpHistory` har to poster dateret 8/10-2026 (284 W og 257 W). Ingen
  forslags-handling kan rette den; kræver kodeændring eller manuel fix.
- FTP-testen ligger tir 9/3 (uge 27). "18/2" i noterne er forældet.
- Japan-ugerne har ski som fri-dage med note, ikke som pas: ingen af
  `sessions.TYPE_MAP`'s typer dækker alpint skiløb, så et planlagt pas
  ville aldrig matche Garmin-aktiviteten.
