# Terugblik Sentinel, 2026-12-30, review M4-01 (#159) proeven P1 tot en met P4

## Wat ging goed
De opdracht noemde de leidende bronnen (issue, ADR-012 tabel Proeven, overlay §5) en gaf een eigen compose-project dat ik mocht afbreken. Daardoor kon ik `down -v` en `start.sh` echt draaien en de lege versie van The Events Calendar reproduceren.

## Wat kon beter
Een mutant in de scratchpad vond `compose.yml` niet, omdat `proef.py` het pad afleidt van zijn eigen map. Ik moest `COMPOSE` in elke kopie vastzetten op de werkmap. Dat kostte een extra stap.

## Wat deed je zelf goed
Naast mutanten die de kerncontrole breken (elke proef gaf MISLUKT) heb ik een mutant gemaakt die de invoer verzwakt (de slugfilter weglaten). Die bleef GESLAAGD geven en liet zien dat P3 de filter niet bewijst. De herstelde controle heb ik met dezelfde mutant nagelopen.

## Wat heb je onderweg zelf verbeterd
De lege versie bleek geen eenmalig toeval: direct na een nieuwe installatie geeft `wp plugin get --field=version` niets, terwijl `wp plugin list --name=... --field=version` wel de versie geeft. Ik heb dat vergeleken in plaats van het als flakiness af te doen.

## Wat kan structureel beter in de opdracht of de afspraken
- Zet in de opdracht: een proefscript controleert dat een filter iets wegfiltert (de lijst is precies het verwachte id), niet alleen dat het verwachte id erin staat.
- Zet in de opdracht: een script dat bij een nieuwe pluginversie opnieuw draait, stopt als de gelezen versie leeg is.
- Zet in de opdracht: een script dat een reviewer kopieert, krijgt paden via een omgevingsvariabele of argument, zodat een kopie in de scratchpad draait.
