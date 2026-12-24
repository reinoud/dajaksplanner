# Terugblik Aegis, securityreview M1-06

Datum: 2026-12-24. Taak: securityreview van de gestagede wijziging voor story M1-06 (passkeys en eigen inlogmethodes in Profiel), branch `feature/8-passkeys`.

## Wat ging goed

De opdracht noemde de besluiten van de regie (challenge in de cookie, SHA-256 in `gebruikte_challenge`, rechten van `planner_web`), zodat ik daartegen kon toetsen en ze niet opnieuw ter discussie hoefde te stellen. De bestaande testset dekte de meeste aandachtspunten al met een eigen test, met de naam als beschrijving. Daardoor bleven zes reproducties in de scratchpad genoeg.

## Wat kon beter

De diff was 51 kB en paste niet in één keer in de uitvoer. Ik moest hem uit een tussenbestand lezen. De tests en de documentatie heb ik daarom alleen op naam en steekproef bekeken.

## Wat deed ik zelf goed

Elke reproductie had een positieve controle: de registratie met de juiste challenge slaagt eerst, pas dan de variant met de inlogchallenge. De rechten heb ik met een eigen query op `information_schema` gemeten, op head en na de downgrade, en niet alleen afgeleid uit de migratietekst.

## Wat heb ik onderweg verbeterd

Mijn eerste reproductie voor de soort van de challenge testte per ongeluk een afwijkende challenge (die test bestond al). Ik heb de volgorde van de optieaanroepen omgedraaid, zodat de sessie echt een inlogchallenge bevatte bij het registreren.

## Wat kan structureel beter

Zet in de opdracht: "Splits de diff voor de reviewer in `app/` en `migrations/` (volledig lezen) en `tests/` en `documentatie/` (alleen op naam toetsen tegen de aandachtspunten)."
