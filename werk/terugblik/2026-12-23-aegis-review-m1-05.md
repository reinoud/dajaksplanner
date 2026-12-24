# Terugblik Aegis, securityreview M1-05

Datum: 2026-12-23. Taak: securityreview van de gestagede wijziging voor story M1-05 "Accounts beheren en herstellen" (issue 7), branch `feature/7-accounts`.

## Wat ging goed

De opdracht noemde de acht aandachtspunten, de vastgelegde besluiten (migratie 0005, `FOR UPDATE`, passkeys pas in M1-06) en de exacte testopdracht. Daardoor kon ik direct gericht lezen. De bouwer had de lastige gevallen al als test: account wisselen, verlopen handeling, racetest met twee verbindingen en downgrade van het recht.

## Wat kon beter

De diff was 31 kB en kwam als bestand terug, wat een extra leesstap kostte. Mijn eigen rechtencontrole ging eerst uit van een fout uitgangspunt: ik verwachtte geen DELETE voor `planner_taken` op `logregel`, terwijl dat recht er sinds migratie 0002 voor de opschoning is (ADR-006).

## Wat deed ik zelf goed

Ik heb de headers voor framing nagezocht voordat ik clickjacking als bevinding opschreef; `frame-ancestors 'none'` staat in `compose.dev.yml`. Elke claim over databaserechten steunt op `has_table_privilege` met de uitkomst, in een test in mijn scratchpad.

## Wat heb ik onderweg verbeterd

Na de mislukte eerste aanname heb ik de matrix van rechten uitgeprint en vergeleken met de grants in de migraties, in plaats van de test aan te passen tot hij slaagde.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Geef de reviewer de lijst van bestaande grants per databaserol (migratie en regel), zodat een rechtencontrole niet van een aanname uitgaat."
