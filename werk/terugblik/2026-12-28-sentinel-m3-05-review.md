# Terugblik Sentinel, review M3-05 (#92)

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor M3-05 "Evenementen van Uit Dordrecht": dekking van de tests, migratie `0016` en de testopstelling.

## Wat ging goed

De opdracht noemde de bronnen, de leidende ADR, de omgeving en wat de regie al had getoetst. Daardoor hoefde ik de proxyproef niet te herhalen en kon ik direct de dekking en de rechten toetsen. Het mutantscript van de bouwer gaf een goede lijst om uit te kiezen.

## Wat kon beter

Mijn eerste opruimopdracht (de markeerbestanden van de mutanten in de scratchpad weghalen) bleef tien minuten hangen op een bevestiging. Dat kostte tijd en leverde niets op. De bestanden staan nog in de scratchpad; ze zijn onschadelijk.

## Wat deed ik zelf goed

Ik heb de mutanten niet in de worktree gezet. Een plugin in de scratchpad vervangt alleen het bovenste statement (functie of toewijzing) waar de mutant in valt, in het eigen namespace van het module, zodat monkeypatches van de tests blijven werken. Een markeerbestand per mutant bewijst dat de mutant echt actief was. De rechten van `planner_api` heb ik met `information_schema` vóór en na de downgrade vergeleken, in plaats van alleen de test van de bouwer te lezen.

## Wat heb ik onderweg verbeterd

De melding "mutant actief" ging eerst via `print`, die pytest in `sessionstart` inslikt; dat werd een bestand. Een mutant in een route met decorators weigert de plugin bewust; die mutant heb ik omgezet naar de constante `MAX_EVENEMENTEN`.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Mutanten draai je met een pytest-plugin in de scratchpad die alleen de geraakte functie of constante in het geladen module vervangt; een functie onder een route-decorator muteer je via de helper die hij aanroept. Ruim de scratchpad niet op met `rm`; dat vraagt een bevestiging die niet komt."
