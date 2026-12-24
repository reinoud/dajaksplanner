# Terugblik Sentinel: review verbindingsfix testopzet (M1-05)

Datum: 2026-12-24
Taak: review van de autouse-fixture `sluit_verbindingen` in `tests/conftest.py` (worktree `dajaks_planner-m1-05`, branch `feature/7-accounts`). Oordeel: akkoord.

## Wat ging goed

De opdracht gaf de diff, de meting van de regie en de scripts kant-en-klaar mee. Met een kopie van `tel.sh` zonder `--ignore=tests/e2e` was de meting inclusief e2e één aanpassing: hoogste aantal verbindingen na een test 0, 203 geslaagd.

## Wat kon beter

De opdracht noemde de E2E-app "met langere scope". De fixture `live` in `tests/e2e/conftest.py` is function-scoped. De vraag of een dispose midden in een sessie iets breekt, speelde dus niet. Een korte blik in de fixture had dat vooraf kunnen beslechten.

## Wat deed ik zelf goed

Ik heb de volgorde van teardown nagelopen (autouse-fixture sluit na `live` en na de rollback van `db_sessie`) en de versie in `uv.lock` (3.1.1) vergeleken met de geïnstalleerde code, waar `_app_engines` op regel 273 staat. Ik heb de alternatieven getoetst aan de losse `create_app()`-aanroepen in vijf testbestanden.

## Wat heb ik onderweg verbeterd

De meting van de regie liet e2e weg. Ik heb die meting met e2e herhaald in mijn eigen scratchpad, zonder iets in de worktree te wijzigen.

## Wat kan structureel beter

Zet in de opdracht: noem de scope van een fixture alleen als die in de code is nagegaan, anders "controleer de scope van fixture X".
