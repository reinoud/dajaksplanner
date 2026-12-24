# Terugblik Aegis: securityreview M1-08

Datum: 2026-12-23
Taak: securityreview van de gestagede wijziging voor M1-08 (technisch log en statuspagina), branch `feature/10-log-en-status`.
Oordeel: akkoord, met één adviespunt over de paginering.

## Wat ging goed

De opdracht noemde de toetspunten, de fixtures en de werkwijze voor de testdatabase. Ik kon daardoor direct reproducties schrijven zonder eerst de testopzet uit te zoeken. De bouwer had de belangrijkste securitytests al gemaakt: het nepgeheim, de downgrade van het leesrecht en de 403 per rol. Mijn werk was daardoor vooral aanvullend.

## Wat kon beter

Mijn eerste assertion op escaping was te grof: `</code><` komt ook voor in gewone opmaak (`</code></td>`). Dat kostte één extra run. De opdracht noemde niet of een 500 bij een extreem paginanummer telt als bevinding. Ik heb het als adviespunt gemeld omdat alleen de beheerder de route bereikt.

## Wat deed je zelf goed

Ik heb eerst een positieve controle gedaan: de kijker krijgt 200 op `/` voordat de 403 op de beheerroutes telt. De rechten heb ik gemeten met een query op `information_schema.role_table_grants` vóór de upgrade, na de upgrade en na de downgrade (`[]`, `['SELECT']`, `[]`). Ik heb ook in de andere worktrees gekeken of een eerdere migratie al een recht op `taakrun` aan `planner_web` gaf. Dat is niet zo, dus de `REVOKE` zet de oude stand exact terug.

## Wat heb je onderweg verbeterd

De escapingtest controleert nu op de concrete payload en op de ge-escapete vorm (`&lt;script&gt;` en `<script`) in plaats van op een algemeen tekenpatroon.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Meld een 500 op een route die alleen de beheerder bereikt als adviespunt, niet als blokkade, tenzij de foutpagina gegevens lekt."
