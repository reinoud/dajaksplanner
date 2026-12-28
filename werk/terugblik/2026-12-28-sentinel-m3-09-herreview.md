# Terugblik Sentinel, herreview herstel M3-09 (#96)

Datum: 2026-12-28. Taak: herreview van de hersteldiff (tests en commentaar) van het dashboard.

## Wat ging goed

De opdracht noemde de mutanten letterlijk en wees naar de bestaande mutantbestanden en de plugin. Daardoor kon ik ze in mijn eigen scratchpad opnieuw maken en binnen een paar minuten draaien. Alle vijf de mutanten vielen op de bedoelde test.

## Wat kon beter

Het hulpscript van de vorige reviewer filtert de uitvoer van pytest zo strak dat de regel van de falende assert ontbreekt. Ik moest elke mutant een tweede keer draaien met `--tb=short` om de regel te melden.

## Wat deed ik zelf goed

Ik heb de mutanten opnieuw gemaakt uit de gestagede code in plaats van de oude bestanden blind te hergebruiken, en eerst een basisrun gedraaid (25 geslaagd, 0 overgeslagen). Ik heb ook gecontroleerd dat de activiteit over de jaarwisseling door geen andere regel wegvalt.

## Wat heb ik onderweg verbeterd

Ik heb het runscript aangepast naar een eigen testdatabase (`planner_sentinel96h_test`), zodat mijn runs die van de vorige reviewer niet raken.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Het mutantscript toont per falende test ook de regel van de assert (pytest `--tb=line`), zodat een herreview niet opnieuw hoeft te draaien."
