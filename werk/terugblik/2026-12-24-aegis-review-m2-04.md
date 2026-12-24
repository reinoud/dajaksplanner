# Terugblik Aegis, securityreview M2-04 (#19)

Datum: 2026-12-24
Taak: securityreview van de gestagede diff voor de TOTP-waarschuwing op `/status`.

## Wat ging goed

De opdracht noemde de toetsvragen, de bestanden en de testomgeving. Daardoor kon ik elke vraag met een regelverwijzing of een gerichte run beantwoorden, zonder te zoeken.

## Wat kon beter

De diff zet een nieuw testblok "# 3." onderaan, na blok "# 5.". Dat is cosmetisch, maar het maakt het testbestand lastiger te lezen.

## Wat deed ik zelf goed

Ik heb de foutsoorten van `Fernet.decrypt` zelf nagelopen met zeven soorten kapotte invoer, in plaats van aan te nemen dat alleen `InvalidToken` voorkomt.

## Wat heb ik onderweg verbeterd

Ik heb de bestaande 403-tests voor bewerker en kijker meegedraaid als positieve controle, zodat de toegangsclaim niet alleen op een regelverwijzing rust.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: noem welke bestaande tests de toegangscontrole al dekken, zodat de reviewer die alleen hoeft te draaien en niet hoeft te zoeken.
