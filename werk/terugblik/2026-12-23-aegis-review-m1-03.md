# Terugblik Aegis, security-review M1-03 (inloggen)

**Datum:** 2026-12-23
**Taak:** security-review van de gestagede diff van story M1-03 (issue #5) vóór de commit.

## Wat ging goed

De opdracht noemde de leidende ADR, de focuspunten en de testdatabase. Daardoor kon ik gericht lezen. De fixtures in `tests/conftest.py` (migratie, `als_rol`, vaste klok) maakten twee reproducties in de scratchpad mogelijk zonder iets in de werkmap te wijzigen.

## Wat kon beter

`psql` staat niet op de machine. Mijn eerste rechtencontrole faalde daarop, en daarna op de testdatabase die nog niet bestond. Pas via een pytest-bestand met de bestaande fixtures lukte het.

## Wat deed je zelf goed

Elke claim over rechten heb ik gecontroleerd met een query op `information_schema.role_table_grants` na upgrade, na downgrade naar 0003 en na een nieuwe upgrade. De blokkade bij gelijktijdige pogingen heb ik met twaalf parallelle pogingen nagelopen, in plaats van op de code te vertrouwen.

## Wat heb je onderweg zelf verbeterd

Ik heb het wachtwoord uit `.env` alleen als variabele gebruikt en de uitvoer niet getoond. Na de mislukte `psql`-aanroep ben ik overgestapt op de fixtures van het project, in plaats van zelf een database aan te maken.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Er is geen `psql`; controleer databaserechten met een pytest-bestand in de scratchpad dat de fixtures `gemigreerde_db`, `alembic_config` en `als_rol` uit `tests/conftest.py` gebruikt."
