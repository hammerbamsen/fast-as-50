# 23/12-2026 (2) — dashboardet opdateres straks efter en planændring

Efter en flytning var plan, Intervals og Outlook rigtige, men `data.json` viste
den gamle dag, indtil næste cron-kørsel (reelt op til flere timer).

## Ændringer pr. fil
- `scripts/apply_edit.py`: `start_dashboard_update()` starter `update-kpi.yml`
  efter hver gemt planændring (også styrkelog og check-in). Fejl er ikke-fatale.
- `.github/workflows/plan-edit.yml`, `plan-inbox.yml`: `actions: write`.
- `scripts/test_apply_edit_entry.py`: 5 nye testtilfælde.
- `docs/PIPELINE.md`: rækkerne for de to workflows.

## Test
- pytest, skemaer og sw.js grønne lokalt. index.html er ikke ændret.

## Ikke verificeret før merge
- Selve starten med GITHUB_TOKEN kan kun prøves på main.
