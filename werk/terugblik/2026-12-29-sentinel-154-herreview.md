# Terugblik Sentinel: herreview #154 (letter van `code`)

Datum: 2026-12-29
Taak: herreview van het herstel voor #154 (`code { font: var(--type-mono); }`, test op `/tokens` met 14px, nieuwe zin in `CHANGELOG.md`).

## Wat ging goed

Het herstel was klein, en de opdracht noemde het meetscript van de vorige reviewer. Daardoor waren meting, testrun en mutant in vier opdrachten klaar. Dezelfde meting op `main` en op de branch leverde precies de getallen uit de changelog op (13 px en 15 px).

## Wat kon beter

Mijn opruimopdracht combineerde `rm -rf` van de mutantkopie met het schrijven van dit bestand. De toestemmingscontrole hield die opdracht tien minuten vast, waardoor ook de terugblik wachtte. De kopie staat nog in de scratchpad.

## Wat deed je zelf goed

De rijhoogte op `/log` gemeten in plaats van geschat: 60,5 naar 59,5 px, dus 1 px verschil. Nagegaan dat de mutant echt de gewijzigde CSS laadde (16px in de foutmelding) en dat de testrun geen overgeslagen tests had.

## Wat heb je onderweg zelf verbeterd

Het meetscript kreeg een tweede test voor de rijhoogte. Het draaiscript zet `PYTHONDONTWRITEBYTECODE`, zodat een meting op de checkout van `main` daar niets achterlaat.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Draai een mutant in een kopie in je scratchpad (`rsync -a --exclude .venv --exclude .git`) met `PYTHONPATH=<kopie>` en `uv run --project <werkmap>`; laat de kopie staan en zet geen `rm -rf` in dezelfde opdracht als ander werk."
