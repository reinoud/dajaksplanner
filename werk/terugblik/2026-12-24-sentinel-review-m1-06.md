# Terugblik Sentinel: review M1-06

Datum: 2026-12-24
Taak: review van de gestagede wijziging voor M1-06 (passkeys en eigen inlogmethodes in Profiel), worktree `dajaks_planner-m1-06`, branch `feature/8-passkeys`. Oordeel: akkoord, met vier lage punten.

## Wat ging goed

De opdracht noemde de besluiten die vastlagen en de afwijkingen van de bouwer apart. Daardoor kon ik elke afwijking los beoordelen zonder de ontwerpkeuzes opnieuw te openen. De suite en de reproductie-aanroep stonden klaar; de volledige suite liep in één keer (341 geslaagd, 0 mislukt, 0 overgeslagen).

## Wat kon beter

De opdracht vroeg om de rechten van `planner_web` met query en uitkomst. Zonder `psql` kan dat alleen via de test of een eigen script. De bestaande migratietest dekte het al, dus ik heb die als bewijs genomen. Een zin in de opdracht dat de migratietest als bewijs mag gelden, had een afweging gescheeld.

## Wat deed ik zelf goed

Ik heb de test op gelijktijdige intrekkingen met een mutant gecontroleerd: zonder `FOR UPDATE` in `eigen_account` faalt de test. Een tweede reproductie toonde dat een nieuwe passkey na intrekken een naam krijgt die al bestaat ("Passkey 2" twee keer).

## Wat heb ik onderweg verbeterd

Eerst wilde ik de UV-browsertest als bewijs voor de servercontrole nemen. Chromium weigert zonder user verification al in de browser, dus de server wordt daar niet geraakt. Ik heb daarom nagegaan dat de unittests met de software-authenticator de weigering op de server dekken, bij registreren en bij inloggen.

## Wat kan structureel beter

Zet in de opdracht: "Een browsertest die een weigering toont, telt alleen als bewijs voor de server als de test laat zien dat het verzoek de server bereikt; anders noemt de bouwer de unittest die de servertak dekt."

Zet in de opdracht: "Vraag bij een migratie met rechten de reviewer om de bestaande migratietest te noemen als bewijs; een eigen query is alleen nodig als de test een recht niet dekt."
