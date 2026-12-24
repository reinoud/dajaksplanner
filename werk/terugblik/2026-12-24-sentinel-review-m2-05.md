# Terugblik Sentinel, review M2-05 (#32)

**Datum:** 2026-12-24
**Taak:** review van de gestagede wijziging voor M2-05, planregels als zuivere laag in `app/planregels/`.

## Wat ging goed

De opdracht noemde de vier keuzes van de bouwer, de leidende ADR en de grens van de story. Daardoor kon ik gericht toetsen. De code is klein en per functie te lezen. Ruff en de volledige suite slaagden (1132 geslaagd, 0 mislukt, 0 overgeslagen).

## Wat kon beter

De importtest leek af, omdat de test zelf drie soorten verboden imports controleert. Pas een mutant met een relatieve import (`from ..models import db`) liet zien dat die door de test glipt. De bouwer testte de importtest alleen met absolute imports.

## Wat deed ik zelf goed

Ik bewees elke conclusie over de tests met een mutant in een scratchpadplugin die alleen de gekozen functie vervangt, en controleerde Pasen tegen een tweede implementatie (`dateutil`) buiten het project. De tzdata-claim in de docstring heb ik in het lokale image nagelopen.

## Wat heb ik onderweg verbeterd

Een eerste Pasen-mutant raakte één jaar en liet maar één test falen. Ik voegde een mutant toe die de formule zelf verandert, zodat zichtbaar werd dat de feestdagtests ook meevallen.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een test die een verbod controleert (imports, rechten, invoer) krijgt een mutant voor elke vorm waarin het verbod kan opduiken, ook relatieve imports en omwegen; noem die vormen in de opdracht aan de bouwer."
