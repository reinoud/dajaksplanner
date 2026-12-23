# Terugblik Sentinel, review M1-02 (log en databaserollen)

**Datum:** 2026-12-23
**Taak:** review van de gestagede wijziging op `feature/4-log-en-rollen`, issue #4.

## Wat ging goed

De opdracht noemde de bekende keuzes, het testcommando en de omgeving. Daardoor kon ik direct toetsen. De suite draaide in één keer: 53 geslaagd, 0 mislukt, 0 overgeslagen; ruff schoon.

## Wat kon beter

De definition of done in de backlog noemt `CHANGELOG.md`, de opdracht noemde alleen `documentatie/beheer/` en ADR-009. Ik vond het ontbreken van de changelogregel pas via de backlog.

## Wat deed ik zelf goed

Ik heb naast de tests ook de draaiende dev-stack gecontroleerd: `web` gebruikt `planner_web` en `/health/ready` geeft 200. Zo is het recht op `alembic_version` ook buiten de test bewezen.

## Wat heb ik onderweg zelf verbeterd

Ik heb de CI-workflow nagekeken, omdat de tests nu een superuser vragen. Die gebruikt de eigenaar uit de servicecontainer, dus CI blijft werken.

## Wat kan structureel beter

Zet in de opdracht: "Toets de documentatie tegen de definition of done van de story, inclusief `README.md` en `CHANGELOG.md` (Onuitgebracht), niet alleen tegen `documentatie/`."
