# Terugblik Aegis, herreview #135 (AEG-13)

Datum: 2026-12-29
Taak: herreview van het herstel van AEG-13 (herkennen van een OOM-lus) in `documentatie/beheer/integratiecontainers.md` en `CHANGELOG.md`.

## Wat ging goed

De opdracht was smal en noemde de hersteldiff apart van de volledige gestagede wijziging. Daardoor was de toets in twee stappen klaar: de diff lezen en met grep nagaan dat nergens meer staat dat `OOMKilled` op `true` het kenmerk is.

## Wat kon beter

De opdracht noemde niet dat Sentinel het gedrag van `OOMKilled` al met een proef had vastgesteld. Dat stond alleen in zijn terugblik. Met die verwijzing in de opdracht had ik zonder twijfel kunnen afzien van een eigen proef.

## Wat deed je zelf goed

Ik heb geen container gestart: het gedrag van Docker (bij elke start zet het `OOMKilled` terug op `false`, het aantal herstarts loopt op) stond vast in de eerdere review en in de proef van Sentinel. Ik heb ook nagegaan dat het nieuwe anker naar "Als de lezing mislukt" in regel 13 bestaat.

## Wat heb je onderweg zelf verbeterd

Ik heb de grep over alle documentatie uitgebreid, niet alleen over de twee genoemde bestanden, om te zien of de oude bewering nog ergens anders stond. Dat was niet zo.

## Wat kan structureel beter

Zet in de opdracht: noem bij een herreview welke eerdere proef het gedrag al heeft vastgesteld, met het pad van de terugblik of het verslag, zodat de reviewer die proef niet opnieuw draait.
