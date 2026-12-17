# 17/12-2026 (6) — ski manglede i fire disciplin-kort

Fundet ved uafhængig QA af dagens ændringer. `AlpineSki`/`BackcountrySki`/
`NordicSki` blev 17/12 lagt i load-tabellen, men ikke i de kort der oversætter
Intervals-typer til disciplin. Otte planlagte off-piste-dage blev derfor vist
forkert flere steder på én gang.

## Ændringer pr. fil

### `scripts/modules/plan_tab.py`
- `TYPE_MAP`: ski → ny disciplin `ski`. Før faldt de til `disc: "free"`, og
  Plan-fanen viste en 5-timers off-piste-dag som **FRI**.

### `index.html`
- `C` (farver): `ski:"#4A6FA5"`. `DISC_LABEL`: `ski:"SKI"`. `ICONS`: ski-ikon.
  Uden disse ville den nye disciplin give blank etiket og `undefined` farve.

### `scripts/modules/outlook_times.py`
- `TYPE_EMOJI`: ski → ⛷. Før gav `TYPE_EMOJI.get(wtype,'🏋')` **vægtstang** på
  alle otte skidage i Outlook — nøjagtig samme fejl som OpenWaterSwim 28/7-2026.

### `scripts/modules/week_brief.py`
- `DISC_NAVN`: AlpineSki → "ski", BackcountrySki → "off-piste", NordicSki →
  "langrend". Før stod der "backcountryski" i push-beskeden.

### `scripts/modules/friel.py`
- `NEVER_HARD_TYPES` udvidet med de tre ski-typer. Klassifikationen hang før på
  at pasnavnet tilfældigvis indeholdt "Z2"; uden det blev en skidag `moderat` og
  kunne vælte 2-moderate-kvoten.

### `scripts/modules/sessions.py`
- Ny gren i det planlagte TSS-estimat: ski slår op i `_LOAD_IF2` i stedet for at
  ramme zone-tabellen. Navnet "Off-piste ski Z2 5 t" gav før zone Z2 →
  0,70²·100 = 49 TSS/time mod 18 i `_LOAD_IF2`, altså 245 mod 90 TSS for én dag.

### `scripts/modules/test_intervals_event.py` (tre nye tests)
- `test_load_if2_vaerdier_er_laaste` — låser hele tabellen.
- `test_build_workouts_har_ikke_sin_egen_load_tabel` — håndhæver enkeltkilden,
  så dubletten ikke kan genopstå uden at en test bliver rød.
- `test_ski_falder_ikke_tilbage_paa_cykelfaktoren`.

### `scripts/modules/test_plan_tab.py`
- Den dynamiske tom-uge-opslag kunne kaste `StopIteration` den dag alle 51
  tds-2027-uger har dage. Bruger nu default None + `pytest.skip`.

## Test
- (a) pytest → 839 passed, 1 skipped. (b) schemas → OK. (c) sw.js → OK.
- (d) index.html inline-scripts → OK.
- `friel.validate` mod live plan.json: uændret, nul HARD, samme fem WARN.
- Efterprøvet: plan_tab `ski`, Outlook `⛷`, week_brief "off-piste",
  `NEVER_HARD_TYPES` indeholder ski, og `entry_load` på en skidag uden "Z2" i
  navnet giver ikke længere `moderat`.

## Ikke verificeret
- Om Tabler-ikonet `ti-ski-jumping` findes i den indlæste ikon-font. Falder det
  tilbage, vises etiketten SKI uden ikon — kosmetisk.
