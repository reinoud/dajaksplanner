# Terugblik Sentinel, review M2-08

Datum: 2026-12-24. Taak: review van de gestagede wijziging voor M2-08 "Kalender en activiteiten plannen" (#35). Oordeel: niet akkoord, op één testgat bij criterium 5.

## Wat ging goed

De opdracht noemde de bronnen, de voorrang van het issuecommentaar, de testdatabase en de keuzes van de bouwer die getoetst moesten worden. Daardoor kon ik direct gericht toetsen. De suite draaide in één keer: 1395 geslaagd, 0 mislukt, 0 overgeslagen, met E2E. Ruff en `alembic heads` waren schoon.

## Wat kon beter

De keuze "bij een idee van een vaste activiteit blijft `jaar` staan" stond in de opdracht, maar niet wat ervan afhangt: de taak `vul_aan` voegt toe met `ON CONFLICT` op de sleutel. Pas met een mutant zag ik dat een `jaar` dat meeloopt een 500 geeft, of een tweede idee. Criterium 5 noemt de taak `ideeen`, maar de tests dekken alleen `herreken`.

## Wat deed ik zelf goed

Ik heb negentien mutanten gedraaid met een plugin die alleen de gewijzigde functie vervangt (via `__code__`, zodat ook de geregistreerde routes geraakt worden). Elke overlevende mutant heb ik met een eigen reproductie nagelopen tegen de echte code. Zo werd duidelijk welke gaten echt in de tests zitten en welke mutant gelijkwaardig is: het log voor de kijker wordt ook door het template afgeschermd.

## Wat heb ik onderweg verbeterd

De eerste opzet van de mutatierunner verwees naar een testbestand dat niet bestaat (`test_ideeen.py`). Dat heb ik vervangen door `test_log.py` en `test_taken.py`. Ook heb ik de decorators uit de bron gehaald voordat de mutant opnieuw werd uitgevoerd, anders zou de blueprint een route twee keer registreren.

## Wat kan structureel beter

Zet in de opdracht: "Noemt een criterium een taak van de worker, dan heeft het een test die die taak zelf aanroept, niet alleen de functie die het scherm gebruikt."

Zet in de opdracht: "Bij een rij met een unieke sleutel die met de hand kan verschuiven, test de bouwer een verschuiving naar een ander jaar of een andere periode, gevolgd door de taak die rijen aanvult."
