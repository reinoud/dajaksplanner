# Terugblik Aegis, securityreview M2-08

Datum: 2026-12-24
Taak: securityreview van de gestagede wijziging voor M2-08 "Kalender en activiteiten plannen" (issue #35). Oordeel: akkoord.

## Wat ging goed

De opdracht noemde de rollen, de vragen, de fixtures en de eigen testdatabase. Daardoor kon ik direct tien gerichte reproducties schrijven en draaien, zonder te zoeken naar de omgeving. De bestaande tests in `tests/test_activiteiten.py` dekten al veel, zodat mijn reproducties vooral de gaten konden vullen.

## Wat kon beter

De vraag over de rechten van `planner_web` op `logregel` overlapte met `test_actor_rol_rechten_beperking_en_de_downgrade_naar_0009`. Die test controleert UPDATE op de kolom, maar niet DELETE op de tabel. Dat zag ik pas na het lezen van de test; een verwijzing in de opdracht naar de bestaande test had tijd gescheeld.

## Wat deed ik zelf goed

Elke weigering heb ik getoetst met een positieve controle ernaast: een geldig CSRF-token voor de kijker, een geslaagde bewerking door de bewerker en de afwezigheid van het neveneffect in de database. Een 403 of 400 telt zo alleen als de controle echt afging.

## Wat heb ik onderweg zelf verbeterd

Ik wilde eerst de hele diff in één keer lezen. Ik heb het daarna beperkt tot `app/` en `migrations/`, en de tests alleen gelezen waar ze een vraag al beantwoordden. Dat hield de review proportioneel.

## Wat kan structureel beter

Zet in de opdracht: "Noem per vraag over rechten of toegang de bestaande test die het al dekt, zodat de reviewer alleen het gat toetst."
