# Terugblik Sentinel, herreview M2-04 (#19)

Datum: 2026-12-24
Taak: herreview van de vier herstelpunten in de gestagede diff van M2-04, en de volledige suite draaien.

## Wat ging goed

De opdracht noemde de oude en de nieuwe diff. Met een `diff` tussen beide was in één stap te zien dat alleen de vier genoemde punten waren gewijzigd en de code in `app/` niet.

## Wat kon beter

Niets wezenlijks. De zoekvraag "uitnodig in combinatie met TOTP" vraagt een zoekopdracht over een paar regels heen; een zoekopdracht per regel mist een zin die over twee regels loopt.

## Wat deed je zelf goed

De herstelpunten getoetst aan de code (`uitnodigen` weigert een account met een methode en verwijst naar Herstellen) en aan `installatie.md`, niet alleen aan de opdracht. De suite gedraaid met `-rs`, zodat overgeslagen tests zichtbaar zouden zijn.

## Wat heb je onderweg verbeterd

De zoekopdracht uitgebreid met twee regels context, zodat ook `docs/` en `CHANGELOG.md` over regelgrenzen heen zijn doorzocht.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: geef bij een herreview de vorige diff mee, zodat de reviewer met één `diff` ziet wat er sinds het eerste oordeel is gewijzigd.
