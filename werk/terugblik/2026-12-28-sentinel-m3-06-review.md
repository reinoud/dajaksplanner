# Terugblik Sentinel, review M3-06 Andere datum

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor #93 in de worktree `dajaks_planner-m3-06`; oordeel akkoord.

## Wat ging goed

De opdracht noemde de leidende bron (ADR-016 v1.12.0 met tabel), de aanvaarde punten en de mutanten die de regie wilde zien. Daardoor kon ik direct toetsen en hoefde ik niets af te stemmen. De volledige suite (1593 geslaagd, 0 mislukt, 0 overgeslagen, E2E inbegrepen) en de veertien mutanten draaiden zonder storing op de eigen testdatabase.

## Wat kon beter

De mutanten draaiden met `-x`, zodat per mutant alleen de eerste falende test zichtbaar is. Voor het venster valt de mutant eerst op een redentest en niet op de test die het venster zelf toetst. Dat is geen gat, maar het zegt minder over welke test het gedrag bewaakt.

## Wat deed ik zelf goed

Ik schreef één import-hook (`mutantlader.py`) die per mutant de tekst in precies één module vervangt en eist dat de oude tekst één keer voorkomt. Zo bleef de worktree onaangeroerd en faalt een mutant met een tikfout luid in plaats van stil te overleven.

## Wat heb ik onderweg verbeterd

Ik voegde vier mutanten toe naast de gevraagde: status idee, vanaf vandaag, volgnummer 1 en het beschermen na het schuiven. Ook die faalden alle vier.

## Wat kan structureel beter

Zet in de opdracht: "Draai mutanten zonder `-x` op het testbestand dat het gedrag toetst, of noem per mutant de test die hem moet vangen, zodat de reviewer controleert dat juist die test faalt."
