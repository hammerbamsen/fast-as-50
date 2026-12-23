# 23/12-2026 — gaten stopper kun nye eller forværrede advarsler

Kennets ønske: en flytning i appen skal synke automatisk. Flytning af Styrke B
fra 23/12 til 25/12 blev holdt tilbage af "CTL-ramp +5,2 i uge 1". Advarslen
stod der i forvejen med +5,4; gaten sammenlignede teksten inkl. tallet.

## Ændringer pr. fil
- `scripts/modules/friel.py`: `severity` (højere = værre) på `ctl_ramp`,
  `taper_ctl_rising`, `hard_per_week`, `easy_days_min`, `vo2_excess` og
  `race_tsb` (sidste også `subject` = løbsdato + side). Grænser uændrede.
- `scripts/modules/edit_apply.py`: `_new_or_worse_warns()` — en WARN med
  severity stopper kun, når den er ny eller værre. HARD-regler er uændrede.
- `scripts/modules/test_edit_apply.py`: 8 nye testtilfælde.
- `scripts/test_build_workouts_plan.py`: testen låste 25/12 som fridag i
  plan.json og blev rød af flytningen. Vælger nu dagene dynamisk.

## Test
- pytest 863 passed, 2 skipped. Skemaer, sw.js og index.html inline: OK.
- Den ægte flytning mod planen før ændringen: warn → ok.

## Ikke verificeret
- En flytning fra selve appen efter push. Garmin kan ikke læses herfra.
