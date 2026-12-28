# Terugblik Sentinel, review M3-01 Robottokens

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor #89 in de worktree `dajaks_planner-m3-01`, met mutanten en de volledige suite.

## Wat ging goed

De opdracht noemde de mutanten, de database, het runcommando en de scratchpad. Daardoor kon ik direct beginnen. De suite (1639 geslaagd, 0 mislukt, 0 overgeslagen, E2E inbegrepen) liep in ruim drie minuten. Alle dertien mutanten zijn gedood, elk door een test op een grenswaarde.

## Wat kon beter

Mijn eerste harnas voor templatemutanten had een fout: `read MOD FILE` in zsh slikt een lege eerste kolom, waardoor de templatemutant als module werd geladen en niets muteerde. De mutanten "prefix" en "hash" leken daardoor te overleven. Pas een losse debugtest liet zien dat het harnas faalde en niet de tests.

## Wat deed ik zelf goed

Een overlevende mutant heb ik niet meteen als bevinding gemeld. Ik heb eerst met een losse reproductie gecontroleerd of de mutatie echt in de HTML stond. Daarna heb ik de "recente inlog"-mutant ook tegen de E2E gedraaid, zodat beide lagen bewezen zijn.

## Wat heb ik onderweg verbeterd

Het harnas geeft nu een vaste plaatshouder (`-`) voor "geen module", en `maak.py` controleert dat de te vervangen tekst precies één keer voorkomt.

## Wat kan structureel beter

Zet in de opdracht: "Draai bij mutatietests eerst één mutant waarvan je zeker weet dat hij faalt, per soort bestand (Python-module en template), voordat je een overlevende mutant als gat in de tests meldt."
