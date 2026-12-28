# Terugblik Sentinel, herreview tekstherstel M3-07 (#94)

Datum: 2026-12-28
Taak: herreview van de hersteldiff `herstel94.diff` (meldingen "om {wat}" in `app/domein/activiteiten.py` en asserts in `tests/test_niet_dit_jaar.py`).

## Wat ging goed
De opdracht was smal en noemde precies de drie vragen, de omgeving en de mutantmethode. Daardoor was de review in drie stappen klaar.

## Wat kon beter
De opdracht vroeg niet of de tak voor status klaar ("Zet haar eerst terug naar idee om …") ook een test heeft. Die heeft hij niet; dat bleek pas bij de grep.

## Wat deed je zelf goed
De mutant raakte beide helpers tegelijk, zodat in één run bleek welke tak wel en welke niet bewaakt wordt. Eerst de originele code gedraaid als nulmeting.

## Wat heb je onderweg verbeterd
De grep breder gezet dan "om te" (ook op "terug naar idee om" en "Toch plannen om"), om te zien welke teksten echt in een assert staan.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: "Vraag bij een tekstherstel of elke tak met de gewijzigde tekst door minstens één assert wordt gedekt, en noem een ongedekte tak als advies."
