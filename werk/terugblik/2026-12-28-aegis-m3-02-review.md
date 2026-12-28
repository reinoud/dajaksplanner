# Terugblik aegis, securityreview M3-02 (#90)

Datum: 2026-12-28. Taak: securityreview van de gestagede diff voor de container `api` achter het entrypoint `intern`.

## Wat ging goed

De opdracht noemde de leidende ADR's, de vragen en wat al getoetst was (proxyproef 48 van 48). Daardoor hoefde ik de proxyproef niet opnieuw te draaien en kon ik me richten op de rechten van `planner_api` en de code.

## Wat kon beter

De diff was groot (70 kB) door documentatie en tests. Ik heb hem in stukken gelezen; een lijst met de bestanden die de beveiliging raken, had dat korter gemaakt.

## Wat deed ik zelf goed

Elke claim over `planner_api` heb ik met een pytest-bestand in de scratchpad getoetst: `has_table_privilege` en `has_column_privilege` per tabel en kolom, en per verboden actie een echte poging. Zo telt een recht via PUBLIC of via een lidmaatschap ook mee.

## Wat heb ik onderweg verbeterd

Eerst wilde ik de chunked body als restrisico melden. Daarna zag ik dat één instelling (`MAX_CONTENT_LENGTH`) het gat dicht voor elke route die een body leest. Dat is nu het advies voor M3-03 en M3-05, in plaats van een los issue.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Noem de bestanden uit de diff die de beveiliging raken; documentatie en tests apart."
