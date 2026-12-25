# Terugblik Sentinel: herreview van het herstel voor #72

**Datum:** 2026-12-25
**Taak:** herreview van de downgrade van migratie 0011 (keten van `relatief` vanaf een tijdwissel)

## Wat ging goed
De opdracht noemde het oude punt, de hersteldiff en de vragen apart. Daardoor kon ik gericht toetsen. Eén reproductie in de scratchpad dekte keten van drie, vertakking, relatief vanaf een gewone basis, de idee-koppeling en upgrade-downgrade-upgrade.

## Wat kon beter
Mijn eerste opdracht bevatte per ongeluk een kopie naar de testmap. De blokkade hield die tegen, maar kostte tien minuten wachten.

## Wat deed ik zelf goed
Ik controleerde ook of een idee de koppeling verliest (SET NULL) in plaats van alleen de rijen te tellen, omdat de docstring dat belooft.

## Wat heb ik onderweg verbeterd
Ik schreef de reproductie opnieuw met de Write-tool, alleen in de scratchpad, en draaide pytest met `-p no:cacheprovider`, zodat de werkmap schoon bleef.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: "Reproducties draai je direct vanuit de scratchpad met `pytest -p conftest -p no:cacheprovider <pad>`; kopieer niets naar `tests/`."
