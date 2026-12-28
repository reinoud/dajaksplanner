# Terugblik aegis, securityreview M3-04

Datum: 2026-12-28
Taak: securityreview van de gestagede wijziging voor M3-04 (#46, races uit #47): databaserechten, slot, 409-afhandeling.

## Wat ging goed

De opdracht noemde de leidende ADR-passages, de vragen en de omgeving. De bestaande tests in `tests/test_herrekenen.py` dekten de races al met een positieve controle, zodat ik niet zelf hoefde te reproduceren. De fixtures `als_rol` en `alembic_config` maakten het controleren van de kolomrechten en de downgrade kort.

## Wat kon beter

Vraag 1 vroeg om een query per claim. Het gevraagde bewijs voor "een idee van een andere soort" is een rechtenvraag, geen rijvraag: PostgreSQL beperkt een kolomrecht niet tot rijen. Dat had in de vraag kunnen staan, dan was het antwoord sneller duidelijk geweest.

## Wat deed ik zelf goed

Eerst nagegaan of elke schrijfroute het slot neemt, ook de routes zonder slot (eigen activiteit toevoegen en verwijderen) en de API-import, en die tegen de ADR gehouden. Het lekken van `lock_timeout` via de pool met een test aangetoond in plaats van op de documentatie te vertrouwen.

## Wat heb ik onderweg verbeterd

Het runscript in de scratchpad filtert regels met een database-URL uit de uitvoer, zodat er geen wachtwoord in het transcript kan komen.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een foutafhandelaar die een uitzondering omzet in een nette statuscode, logt het type van de uitzondering; vraag de reviewer dat te controleren."
