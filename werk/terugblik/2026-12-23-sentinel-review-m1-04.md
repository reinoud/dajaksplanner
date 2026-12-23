# Terugblik Sentinel, review M1-04 (rollen en standaard geweigerd)

**Datum:** 2026-12-23
**Taak:** review van de gestagede wijziging voor issue #6, criteria 1 tot en met 5 en de seed.

## Wat ging goed

De opdracht noemde de bronnen met hun rangorde (ADR-015 boven het issuecommentaar, het commentaar boven de issuetekst), de testdatabase en de twee mutaties die de regie al had gedraaid. Ik hoefde die niet te herhalen. De suite draaide in één keer: ruff schoon, 154 geslaagd, 0 mislukt, 0 overgeslagen, de e2e-test inbegrepen.

## Wat kon beter

De opdracht zei niet dat `uitnodigen` op de CLI alleen een beheerder maakt. Dat moest ik in `app/cli.py` nagaan om te zien dat de handleiding een rolwijziging door de beheerder beschrijft die er pas met M1-05 is.

## Wat deed je zelf goed

Ik draaide drie eigen mutaties naast die van de regie: een bewerker die alles mag, HEAD en OPTIONS vrij, en POST vrij. Alle drie vielen om op de test van criterium 1. Daarmee is ook de dekking per methode aangetoond en niet alleen gelezen.

## Wat heb je onderweg zelf verbeterd

Ik controleerde eerst met `git diff` of de werkmap gelijk was aan de index. Alleen de overlay had een ongestagede wijziging, zonder code, dus de suite toetste de gestagede code.

## Wat kan structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "Noem per handeling in de handleiding of de route of het commando er al is; een rolwijziging door een beheerder volgt met M1-05."
- Zet in de opdracht: "Een url_map-test sluit per rol de eigen lijst uit, niet de bewerkerslijst voor beide rollen."
