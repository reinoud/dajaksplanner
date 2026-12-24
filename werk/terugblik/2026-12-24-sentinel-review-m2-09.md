# Terugblik Sentinel, review M2-09 (#36) en restpunten #54

**Datum:** 2026-12-24
**Taak:** review van de gestagede wijziging voor de waarschuwingen W1 tot en met W8 en de punten uit #54, met mutanten en de volledige suite.

## Wat ging goed

De opdracht noemde de uitleg van de regie naast de ADR, de testdatabase en het pad voor mutanten. Daardoor kon ik direct beginnen. De suite liep in één keer: 1462 geslaagd, 0 mislukt, 0 overgeslagen. De pure laag is goed getest: 20 van de 21 mutanten in `app/planregels/waarschuwingen.py` vallen om.

## Wat kon beter

De vraag naar mutanten ging alleen over `app/planregels/waarschuwingen.py`. De uitzondering op W6 staat in `app/domein/waarschuwingen.py` (`plan_van`), en daar overleefden drie van de vier voorwaarden. Dat vond ik alleen omdat ik verder keek dan de opdracht.

## Wat deed ik zelf goed

Ik zag dat de mutant voor 2 januari op de verkeerde test faalde. De oorzaak was een verouderde `.pyc`: twee mutanten met dezelfde grootte binnen dezelfde seconde. Ik heb alle mutanten opnieuw gedraaid zonder bytecodecache. Ik heb ook de mutanten van de domeinlaag gedraaid op `tests/test_activiteiten.py`.

## Wat heb ik onderweg verbeterd

Het mutatiescript verwijdert nu voor elke run de `.pyc` van het gemuteerde module en draait met `PYTHONDONTWRITEBYTECODE=1`. Na afloop is de werkmap gelijk aan de staging (`git diff --stat` leeg).

## Wat kan structureel beter

- Zet in de opdracht: "Toets met mutanten ook de plek waar de aanroeper een regel beslist (zoals `plan_van` voor W6), niet alleen de pure laag."
- Zet in de opdracht voor reviewers: "Draai mutanten met `PYTHONDONTWRITEBYTECODE=1` en verwijder de `.pyc` van het gemuteerde module voor elke run; anders kan een mutant de bytecode van de vorige laden."
- Zet in de opdracht voor de bouwer: "Geef elke voorwaarde van een besluit van de stakeholder een eigen testgeval, ook als de voorwaarde buiten `planregels` staat."
