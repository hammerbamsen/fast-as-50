# 14/12-2026 — Krop-kortet sagde "På plan" med 2,3 kg over korridoren

## Problemet
7d-snittet lå 74,4 kg mod forventet 72,1 — 2,3 kg over glidepath'en, og
noten sagde selv "over korridoren". Overskriften sagde alligevel **På plan**
i grønt. Årsag: `glidepath()` lod 2-mandags-reglen (uden for korridoren to
mandage i træk) bestemme `status` og faldt tilbage til `'plan'`, så længe
reglen ikke var udløst. Filteret var tænkt som støjdæmpning, men blev læst
som en påstand om, at alt var efter planen.

## Ændringer pr. fil
- `scripts/modules/body.py` — `glidepath()`: `status` er nu altid dagens
  stilling mod korridoren (`foran` / `plan` / `bagud`). 2-mandags-reglen
  flyttet til nyt felt `confirmed` (bool). Er stillingen uden for
  korridoren og endnu ikke bekræftet, sætter noten datoen:
  "over korridoren — bekræftes tidligst mandag 21/12". `mondays` uændret.
  Docstring opdateret.
- `scripts/modules/coach_context.py` — `body.cut` får `statusConfirmed`, så
  coachen kan se forskel på bekræftet og ubekræftet stilling.
- `scripts/modules/test_body.py` — to tests opdateret, én ny
  (`test_status_uden_for_korridoren_er_aldrig_paa_plan`) der fastholder
  dagens tal: 2,3 kg over korridoren giver "Bagud", ikke "På plan".

Ingen ændringer i `index.html`: kortet læser `status` og `note`, så
overskrift, farve og undertekst følger med af sig selv.

## Test
- (a) `pytest scripts/modules/ scripts/test_*.py` — 823 passed, 1 skipped
- (b) `schemas/validate.py` — alle OK (body har ikke noget skema)
- (c) `node --check sw.js` — OK
- (d) index.html inline-scripts — 3 scripts, 0 fejl

## Ikke verificeret
- Visningen i appen er ikke set med nye data: `data.json` skrives først af
  næste `update-kpi`-kørsel. Indtil da viser kortet den gamle tekst.
- Ugekvoten for uge 52 siger `haard: 0`, men tirsdag 22/12 har VO2 10x1.
  Uberørt her.
