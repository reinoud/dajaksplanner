# Terugblik Sentinel, review M2-06

**Datum:** 2026-12-24
**Taak:** review vóór de commit van M2-06 (#33), vaste gegevens en de taak `ideeen`

## Wat ging goed

De opdracht noemde de leidende bron (de uitwerking in het issue), de aanvaarde afwijkingen en de mutaties die minstens nodig waren. Daardoor hoefde ik niets te raden over wat buiten scope viel. De suite, de E2E en de mutaties draaiden zonder omgevingsproblemen op een eigen testdatabase.

## Wat kon beter

De negen mutatieruns achter elkaar duurden ruim 12 minuten en liepen over de timeout van de voorgrond heen. Alleen de geraakte testbestanden draaien had volstaan voor het doden van een mutant, met één volledige run vooraf.

## Wat deed ik zelf goed

Elke mutant verving alleen de functie of de constante die hij muteerde, ook waar een functie al bij het importeren in een dataclass of een andere module zat (`Soort.controle`, `taken.vul_aan`). De rechten heb ik naast de test ook direct uit `information_schema` gelezen, vóór en na de downgrade.

## Wat heb ik onderweg verbeterd

Een eerste mutant voor dubbele feestdagen zou door de unieke sleutel in de database toch geblokkeerd worden. Ik heb een tweede mutant toegevoegd zonder `ON CONFLICT`, zodat de test de controle zelf raakt en niet alleen de database.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Draai mutaties alleen op de testbestanden die de gemuteerde code raken, met `pytest -x`; de volledige suite draait één keer zonder mutant."
