# 17/12-2026 (10) — campgulvet var hardkodet til Mallorca

Fundet da Alpelejren (uge 46, 19.-25./7-2027) blev gate-simuleret: den fik
TSB-gulvet −30 i stedet for −35, selv om `blockType` er CAMP.

## Ændring

### `scripts/modules/friel.py`
- `_camp_weeks()` matchede kun rejse-ophold hvis navn indeholdt "mallorca".
  Alpelejren hedder "Alpelejr #4" og faldt derfor udenfor.
- Kilden er nu `blockType == "CAMP"` fra `weeks_meta`. Rejse-ophold tælles
  stadig med, så en lejr der kun står i `travel`, ikke falder ud; nøgleordene er
  udvidet til mallorca / lejr / camp / alpe.
- Virkning: lejrugerne 21 (Japan), 46 (Alperne) og de øvrige CAMP-uger får nu
  det dybere gulv, som reglen altid har været tiltænkt.

## Test
- (a) pytest → 850 passed, 1 skipped. (b) schemas → OK. (c) sw.js → OK. (d) index.html → OK.
- `friel._camp_weeks()` mod den rigtige plan: uge 3, 4, 17, 18, 21, 27, 28, 31,
  32, 33, 35, 36, 46. Uge 21 og 46 er nye; resten blev allerede fanget via
  "mallorca" i rejsenavnet.

## Fund undervejs — rapporteret, ikke rettet her
Alpelejrens eget `tssTarget` på 850 brød det HÅRDE ramp-loft (+8,3 mod 8) ved
den CTL Kennet reelt når. Gaten havde aldrig set det, fordi ugen ingen dage
havde og projektionen derfor stoppede 4/4. Lejren er skåret til 750 i
forslaget `2026-12-17-juli-dage`.
