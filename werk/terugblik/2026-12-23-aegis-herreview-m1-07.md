# Terugblik Aegis, herreview herstel M1-07

Datum: 2026-12-23. Taak: herreview van het herstel op story M1-07 (issue #9), downgraderechten en controle binnen de lock.

## Wat ging goed

De opdracht noemde de twee punten, de herstel-diff en de testdatabase. Daardoor bleef de review klein: twee bestanden lezen, de rechten in 0002 en 0003 naast elkaar leggen, de suite draaien.

## Wat kon beter

Niets wezenlijks. De diff van het herstel stond los van `git diff --cached`; dat scheelde zoekwerk.

## Wat deed ik zelf goed

Ik heb nagegaan dat 0002 geen UPDATE op `taakrun` aan `planner_taken` geeft. Alleen dan is een `REVOKE UPDATE` op tabelniveau in de downgrade precies goed en neemt die niets weg wat 0002 nodig heeft.

## Wat heb ik onderweg zelf verbeterd

De opdracht voor de suite met `.env` heb ik meteen in een script in de scratchpad gezet, zodat de waarde nergens in de uitvoer verschijnt.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: lever bij een herstel na review de losse herstel-diff mee naast `git diff --cached`, en noem welke eerdere migratie de rechten bepaalt waarnaar de downgrade terug moet.
