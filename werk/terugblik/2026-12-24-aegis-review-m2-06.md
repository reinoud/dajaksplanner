# Terugblik Aegis, securityreview M2-06

**Datum:** 2026-12-24
**Taak:** securityreview van de gestagede diff van M2-06 (issue #33) vóór de commit.

## Wat ging goed

De opdracht noemde de toetspunten, de fixtures en de testdatabase. Daardoor kon ik in één scratchpadbestand de rechten opvragen (`information_schema.role_table_grants` en `column_privileges`), 14 weigeringen en 5 toegestane statements per rol toetsen, en de HTTP-routes met positieve controle nalopen. 22 tests, alle groen.

## Wat kon beter

Twee van mijn eigen reproducties faalden de eerste keer op een fout in de test zelf: een UPDATE op een lege tabel geeft 0 rijen, en de fixture `klok` is een namespace en geen functie. Dat kostte een extra run.

## Wat deed ik zelf goed

Ik toetste niet alleen de UPDATE-kolomrechten die de bestaande test dekt, maar ook INSERT. Daar zat het enige punt: `planner_web` mag bij een nieuwe vakantie of een nieuw evenement `bron_sleutel` en herkomst `import` zetten, terwijl de docstring van de migratie het tegendeel zegt.

## Wat heb ik onderweg verbeterd

Na de eerste run heb ik de toetsing op lege tabellen aangepast: geen `permission denied` telt als bewijs van het recht, ook bij 0 rijen.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Kolomrechten gelden voor INSERT én UPDATE; toets beide met `has_column_privilege(rol, tabel, kolom, 'INSERT')` en `'UPDATE'`."
