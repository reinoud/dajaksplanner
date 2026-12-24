# Terugblik Sentinel: review release 0.1.0

**Datum:** 2026-12-24
**Taak:** review vóór commit van release 0.1.0 (versienummer, CHANGELOG, statusdocumenten)

## Wat ging goed
De opdracht noemde de toetspunten, het pad naar uv en de issues. Daardoor was de review in een paar aanroepen klaar.

## Wat kon beter
De paragraaf "Nieuw" groeide per story onder "Onuitgebracht". Daardoor staat er bij de rollen nog "nu de startpagina en uitloggen", terwijl Profiel later ook voor kijker en bewerker openging.

## Wat deed je zelf goed
Ik heb steekproeven tegen de code gedaan (migraties 0004 tot en met 0007, `webauthn` 3.0.1 in de lock, `PER_PAGINA = 50`, opschoning van challenges, de rolsets) en heb het niet bij het lezen van de tekst gelaten.

## Wat heb je onderweg verbeterd
Ik heb gecontroleerd dat de branch gelijk is aan `main`, zodat "klopt met de code op main" ook echt over deze code gaat.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: "lees bij een releaseparagraaf elke regel als eindstand van de release; een regel die een latere story heeft ingehaald, wordt bijgewerkt."
