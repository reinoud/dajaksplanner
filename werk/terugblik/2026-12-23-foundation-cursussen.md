# Terugblik: besluiten cursussen, tochten, schooljaren en Uit Dordrecht verwerken

**Datum:** 2026-12-23
**Taak:** besluiten van de stakeholder van 2026-12-23 verwerken in ADR-009, ADR-012, ADR-016 en ADR-017

## Wat ging goed

De besluiten waren concreet, met namen van categorieën, tijden en soorten. De zoeklijst met oude termen in de opdracht maakte de controle na afloop snel. De ene GET op Uit Dordrecht bevestigde de drie slugs.

## Wat kon beter

De opdracht noemde ADR-009 niet, terwijl `BRON_URL`, `BRON_CATEGORIE` en `LEES_INTERVAL` daar staan. Ik vond dat pas met `grep`. "Geen grens op een lopend schooljaar" liet twee lezingen toe: geen horizon, of ook oudere schooljaren ophalen. Ik koos het eerste.

## Wat deed ik zelf goed

Ik werkte de twee voorbeelden van de cursusregel uit voordat ik de tekst schreef. Daaruit kwamen twee regels die anders ontbraken: alleen opdrachten heropenen waarvan de les nog niet gepubliceerd is, en een vaste begindatum zodra er een les op de site staat. Extra tekst bleef op 447 woorden.

## Wat heb ik onderweg verbeterd

De 404-regel werd eenvoudiger: één rij in plaats van twee, met `site_leeg` als er geen enkel schooljaar binnenkomt. Ik zag dat W5 voor de training niet meer kan voorkomen en zette dat als open vraag.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: noem bij een besluit over een instelling ook ADR-009, waar alle variabelen staan.
Zet in de opdracht: bij een besluit dat een soort vastlegt (dag, tijd), vraag het agent welke bestaande waarschuwingen daardoor niet meer kunnen voorkomen.
