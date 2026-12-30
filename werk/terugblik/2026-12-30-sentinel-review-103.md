# Terugblik Sentinel, review #103

Datum: 2026-12-30. Taak: review vóór commit van de test op een vakantie van voor dit jaar (`tests/test_vaste_gegevens.py`), branch `fix/103-oud-in-pagina`.

Oordeel: akkoord.

## Wat ging goed

De opdracht noemde het script, de testdatabase, de plek voor de mutant en het verschil tussen issuetitel en test. Daardoor kon ik direct toetsen: 90 geslaagd, 0 overgeslagen, en de mutant (de vakantie in 2026 in plaats van 2025) faalt op de juiste assert (regel 355).

## Wat kon beter

Het script draait vast `tests/test_vaste_gegevens.py`. Een mutant buiten de testmap vindt de fixtures uit `tests/conftest.py` niet vanzelf. Ik moest zelf uitzoeken dat `-p tests.conftest` met het pad van de kopie werkt.

## Wat deed ik zelf goed

De mutant draaide naast het origineel in één run (`-k` op de test), zodat het verschil in dezelfde omgeving zichtbaar was. De worktree bleef ongewijzigd; gecontroleerd met `git diff --cached --stat`, `git diff --stat` en `git status`. Ook gecontroleerd dat de nieuwe naam nergens in `app/` voorkomt.

## Wat heb ik onderweg verbeterd

Eerst wilde ik het testbestand in de worktree tijdelijk vervangen. Dat bleek niet nodig: de kopie in de scratchpad draait met de conftest als plugin.

## Wat kan structureel beter

Zet in de opdracht: "Een mutant in de scratchpad draai je met `<script> -p tests.conftest -k <testnaam> <pad naar kopie>`; het origineel loopt dan in dezelfde run mee als controle."
