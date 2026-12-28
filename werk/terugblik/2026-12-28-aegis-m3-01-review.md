# Terugblik Aegis, securityreview M3-01 Robottokens

**Datum:** 2026-12-28
**Taak:** securityreview van de gestagede diff voor issue #89 (robottokens), oordeel akkoord.

## Wat ging goed

De opdracht noemde de leidende ADR, de vier vragen, de fixtures en de testdatabase. Daardoor kon ik direct een eigen pytest-bestand schrijven en de rechten met `has_table_privilege` en `has_column_privilege` vastleggen. De bestaande tests dekten CSRF, rol, recente inlog en grote id's al; ik hoefde alleen de randgevallen te toetsen.

## Wat kon beter

Mijn eerste testrun faalde op drie tests omdat ik `"cli"` als actor gaf in plaats van `log.CLI`. Een blik op de signatuur van `log.schrijf` vooraf had die run bespaard.

## Wat deed ik zelf goed

Ik heb de vraag over de rechten van `planner_web` gewogen tegen de rechten die de rol al heeft (INSERT en UPDATE op `gebruiker`), in plaats van INSERT op `robottoken` los te beoordelen. Ik controleerde ook `hide_parameters` voordat ik een lek via een IntegrityError meldde.

## Wat heb ik onderweg verbeterd

Na de mislukte run de actor in het script gecorrigeerd en de suite opnieuw gedraaid: 19 geslaagd, 0 overgeslagen.

## Wat kan structureel beter

Zet in de opdracht: "Noem de waarde voor `actor` en andere domeinobjecten die een reproductie nodig heeft (bijvoorbeeld `log.CLI`), of verwijs naar een bestaande test die ze gebruikt."
