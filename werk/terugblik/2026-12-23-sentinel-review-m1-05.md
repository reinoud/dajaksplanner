# Terugblik Sentinel, review M1-05

Datum: 2026-12-23. Taak: review van de gestagede wijziging voor story M1-05 "Accounts beheren en herstellen" (issue #7), branch `feature/7-accounts`.

## Wat ging goed

De opdracht noemde de bronnen, de vastgelegde besluiten, de acht afwijkingen en het suitescript. Daardoor kon ik direct toetsen. De suite draaide in de achtergrond terwijl ik de diff las: 201 geslaagd, 0 mislukt, 0 overgeslagen, ruff schoon.

## Wat kon beter

De webtests draaien als superuser. Of de accounthandelingen als `planner_web` werken, moest ik zelf in een reproductie aantonen. De opdracht vroeg erom, maar de conftest biedt er geen fixture voor.

## Wat deed ik zelf goed

Ik heb twee claims met een reproductie getoetst in plaats van ze uit de code af te leiden: de racetest faalt zonder `FOR UPDATE`, en de hele reeks handelingen slaagt met `SET ROLE planner_web`. Een parametrisatie die een logactie uit de handelingsnaam afleidt, heb ik met één regel Python nagerekend. Zo bleek de controle "geen logregel" leeg.

## Wat heb ik onderweg verbeterd

Ik heb gecontroleerd op welke revisie de parallelle migratie 0006 van M1-08 bouwt. Die bouwt op 0004, dus na beide merges zijn er twee heads.

## Wat kan structureel beter

- Zet in de opdracht: "Bij parallelle stories met een migratie legt de regie vooraf de volgorde van `down_revision` vast."
- Zet in de opdracht: "Een test die een afwezige logregel controleert, noemt de logactie letterlijk en leidt haar niet af uit een andere naam."
- Zet in de opdracht: "Een nieuwe rechtenwijziging krijgt naast de `als_rol`-test één domeintest die als `planner_web` draait."
