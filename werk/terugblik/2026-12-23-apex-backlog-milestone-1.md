# Terugblik apex: backlog milestone 1

**Datum:** 2026-12-23
**Taak:** backlog voor milestone 1 (basis) opstellen in `werk/backlog/milestone-1-basis.md`

## Wat ging goed

De opdracht noemde de ADR's bij bestandsnaam, de rollen en wat buiten de milestone valt. Daardoor kon ik zonder vragen vooraf beginnen. De ADR's zijn concreet genoeg om acceptatiecriteria direct uit te halen, met getallen als 10 minuten, vijf pogingen en 5 jaar.

## Wat kon beter

De opdracht zei niet welk soort story-ID ik moest gebruiken. Ik koos `M1-01` tot en met `M1-09`, die niet botsen met de ADR-nummers. De ADR's zeggen niets over uitloggen en over een logregel bij inloggen; dat ontdekte ik pas tijdens het schrijven van de criteria.

## Wat deed ik zelf goed

Ik heb gemeld welke onderdelen buiten de opdracht toch in de basis moeten: de worker met de opschoning en `taakrun` (ADR-006, ADR-010). Gaten in de ADR's staan als open vraag met een veilige standaardkeuze, en alleen de twee die echt iets tegenhouden zijn blokkerend.

## Wat heb ik onderweg verbeterd

In M1-04 verwees de route naar de CLI om een kijker te maken, terwijl de CLI volgens ADR-001 alleen een beheerder maakt. Ik heb dat vervangen door het seedscript uit open vraag 8.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Noem het formaat van de story-ID's en of ze later de issuenummers worden." En: "Zeg of de ADR's met status Voorstel als vastgesteld gelden voor de bouw."
