# Terugblik Bedrock, M3-08 Waarschuwing tijdens het invullen (#95)

Datum: 2026-12-28. Taak: `waarschuwing.js` en `GET /activiteiten/waarschuwingen` bouwen.

## Wat ging goed
- De opdracht noemde de bronnen, de rollen, de klokdatum en de besluiten (geen migratie, hetzelfde sjabloondeel, 300 ms). Daardoor was er geen open vraag.
- `lees()` hergebruiken gaf de uitkomst van na het verzenden zonder tweede opbouw. De route voegt alleen invoercontrole (422) toe.
- Mutanten per soort bestand (Python, template, script) werden allemaal gevangen, ook het mutantscript voor het id.

## Wat kon beter
- Het bestaande E2E-bestand `test_waarschuwingen_e2e.py` eiste `to_have_count(0)` voor het veld bij een rustige datum. De opdracht noemde niet dat het veld nu altijd staat; ik vond het pas bij het schrijven van de nieuwe E2E.
- De lijst in `_va_formulier.html` toont bij een cursus geen dag per les (`met_dag` is onwaar). Mijn eerste test ging daar van uit.

Na de review: het script liet een gevolgde redirect door (verlopen sessie gaf de inlogpagina in het veld), en geen test faalde als het `id` niet meeging. Ik testte alleen de route en de succespaden van het script, niet de uitvallen van de omgeving om het script (sessie weg, antwoord geen fragment). Een eigenschap die het script moet meesturen hoort in een E2E die de aanroep zelf controleert, niet alleen in een routetest.

## Wat deed je zelf goed
- Een eigen `id` voor de bestaande activiteit meegegeven en getest: zonder die uitsluiting waarschuwt een activiteit die van soort wisselt tegen haar oude opgeslagen plaats (W2).
- De CSP in de E2E komt uit `docker-compose.yml`, niet uit een eigen kopie, zodat de test meebeweegt met de labels.

## Wat heb je onderweg verbeterd
- De status-div werd eerst alleen getoond bij een waarschuwing; nu staat hij altijd bij het datumveld van de twee activiteitformulieren (`live`), met `aria-describedby` dat er altijd naar wijst.
- `ruff format` brak mijn commentaarregel in het oude E2E-bestand; opnieuw geformatteerd en de test gedraaid.

## Wat kan structureel beter in de opdracht
- Zet in de opdracht: "Noem bij een element dat voortaan altijd in de pagina staat (zoals een leeg `role="status"`-veld) de bestaande tests die zijn afwezigheid controleren (`to_have_count(0)`, `not in`), zodat de bouwer ze meeneemt."
- Zet in de opdracht: "Zeg bij een tekst die 'gelijk' moet zijn aan een bestaande tekst welke velden daarin staan (zoals de dag per les) en of het script ze moet meegeven."
