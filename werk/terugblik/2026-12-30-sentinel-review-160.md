# Terugblik Sentinel, review M4-02 (#160)

Datum: 2026-12-30. Taak: review vóór de commit van M4-02, het lezen van dajaks.nl aan de kant van de planner.

## Wat ging goed
De opdracht noemde de bronnen, de keuzes van de regie en de overgenomen afwijkingen. Daardoor hoefde ik geen keuze als bevinding te melden die al besloten was. De testopzet van de bouwer (`act`, `zet`, `zet_bekend`) was direct herbruikbaar voor mijn eigen proeven.

## Wat kon beter
De mutantreeks liep langer dan 600 seconden en ging naar de achtergrond. Met `-x` per mutant was dat te voorkomen geweest door de reeks in twee delen te splitsen.

## Wat deed ik zelf goed
Ik muteerde in een kopie van de werkmap in de scratchpad, met de `.venv` van de werkmap. Zo bleef de werkmap onaangeroerd en kon ik ook de migratie muteren, die alembic per run opnieuw van schijf laadt. Ik keek verder dan de API: een activiteit uit jaar 9999 of 0001 slaat de API op, maar de pagina van die activiteit geeft 500 (SEN-01).

## Wat heb ik onderweg verbeterd
De twee overlevende mutanten (dashboard `komende_ideeen` en `start.html`) heb ik nagelopen op bereikbaarheid in plaats van ze als gat in de tests te melden: beide filters zijn nu onbereikbaar, want een activiteit van de site is nooit een idee.

## Wat kan structureel beter
Zet in de opdracht: "Een grens op invoer van buiten (jaar, lengte, bereik) gelijk aan de grens van het webformulier, en toets met een test dat de pagina's van de planner de uiterste geldige waarde tonen zonder 500."
