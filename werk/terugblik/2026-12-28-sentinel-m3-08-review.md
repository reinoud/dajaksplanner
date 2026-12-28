# Terugblik Sentinel, review M3-08 Waarschuwing tijdens het invullen (#95)

Datum: 2026-12-28. Taak: de gestagede diff van M3-08 beoordelen, met mutanten, zonder de worktree te wijzigen.

## Wat ging goed
De opdracht noemde de zeven vragen, de omgeving, de database en de mutanten die ten minste moesten draaien. De route en de tests waren klein, dus de review paste in een paar runs.

## Wat kon beter
De opdracht vroeg naar ongeldige invoer, maar niet naar een sessie die verloopt tijdens het invullen. Dat bleek de enige echte fout: na een redirect naar `/inloggen` zet het script de hele inlogpagina in het statusveld. Ik vond die pas toen ik nakeek wat de route geeft zonder inlog.

## Wat deed je zelf goed
Ik heb de fout eerst in een echte browser gereproduceerd, in de scratchpad, voordat ik hem meldde. Elke overlevende mutant heb ik gewogen: equivalent (de regex van het id), of een gat in de tests (het `id` in het script).

## Wat heb je onderweg verbeterd
Een eerste templatemutant gaf een 500 door een ontbrekende import en zei dus niets over de tekst. Ik heb hem vervangen door een mutant die de lijst met dag per les toont. Die viel op de gelijkheidstest.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: "Toets bij elk script dat `fetch` gebruikt wat het doet als de sessie is verlopen (een redirect naar `/inloggen` met status 200), naast een foutstatus."
