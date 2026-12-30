# Terugblik Sentinel, herreview #175 (titels uit BRON_TITELS)

**Datum:** 2026-12-30
**Taak:** herreview vóór commit van feature/175-titels, herstelpunten 1 tot en met 7 uit de vorige review.

## Wat ging goed

De opdracht noemde de herstelpunten per nummer, met wat al gegeven was en niet opnieuw getoetst hoefde. Daardoor bleef de review beperkt tot de diff van het herstel. De bouwer had per herstelpunt een test die op een mutant faalt; alle zeven mutanten stierven.

## Wat kon beter

De claim "draai.sh volledig geslaagd" was zonder Docker niet direct na te gaan. Ik heb de nepbron daarom buiten Docker gedraaid, op 127.0.0.1 met een vrije poort, met `lees` en de standaardinstelling ertegen. Dat toetst de nepbron en het filter, maar de keten met container, API en database blijft ongetoetst.

## Wat deed je zelf goed

Mutanten via een pytest-plugin in de scratchpad (`-p mutant_plugin`, met `PYTHONPATH`) die de bron in het geladen module opnieuw uitvoert. Zo bleef de worktree onaangeroerd en kon elke mutant met één omgevingsvariabele draaien. Ook de randen van de invoervalidatie apart nagelopen: `\x1c` tot `\x1f`, `\x85` en `\u2028` worden een spatie, een surrogaat uit ongeldige UTF-8 in de omgeving komt door de controle.

## Wat heb je onderweg verbeterd

Een `;` in de instelling splitst de titel, dus `&amp;` kan in `BRON_TITELS` niet voorkomen. De test die `&amp;` in de zoektitel meegeeft, roept `lees` direct aan en dekt daarmee een invoer die via de instelling niet kan ontstaan. Dat is als opmerking gemeld, niet als blokkade.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Een nepbron of nepdienst voor draai.sh is buiten Docker te toetsen door het script met `exec` op 127.0.0.1 en een vrije poort te starten; doe dat in plaats van draai.sh als de container zelf niet is gewijzigd."
