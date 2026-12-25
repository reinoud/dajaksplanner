# Terugblik Aegis, securityreview #72 (basis tijdwissel bij relatief)

Datum: 2026-12-25. Taak: securityreview van de gestagede diff, beperkt tot formulierinvoer.

## Wat ging goed
De opdracht noemde de precieze vragen, de omgeving en de fixtures. De diff was klein; de validatie zit op één plek (`_basis`), zodat de toets snel ging.

## Wat kon beter
De helper `post` haalt het CSRF-token van het pad zelf; bij de verwijderroute moet `formpad` mee. Dat kostte één extra run.

## Wat deed ik zelf goed
Voor elke weigering een positieve controle: dezelfde invoer als bewerker slaagt (302), en bij elke 422 of 403 gecontroleerd dat het aantal rijen gelijk blijft.

## Wat heb ik onderweg verbeterd
Ik zette per ongeluk een kopie van de reproductie in `tests/`; direct verwijderd en de tests vanuit de scratchpad gedraaid met `--rootdir=.`.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: "draai reproducties vanuit de scratchpad met `pytest -p conftest --rootdir=. <scratchpadbestand>`; geef bij een POST naar een route zonder eigen formulier `formpad` mee aan `tests.hulp.post`."
