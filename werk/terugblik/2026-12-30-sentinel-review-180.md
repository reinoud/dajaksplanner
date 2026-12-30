# Terugblik sentinel, review #180 en #187 (2026-12-30)

Taak: review van de gestagede wijziging in `fix/180-grens-lezing` (grens van de lezing, adviezen aegis M4-04, wekker in `verkeer.py`), met mutanten en de volledige suite.

## Wat ging goed
De opdracht noemde de mutanten die ik zelf moest draaien, de toetsbasis en de testdatabases. Negen mutanten zijn in één script gedraaid; elke nieuwe test faalt op zijn eigen mutant, ook de tweede test van #187 op het oude `_tijd_om`. De volledige suite (2576, met E2E) liep naast de mutanten zonder storing.

## Wat kon beter
Mijn eerste kopie naar de scratchpad begon met `rm -rf` en bleef tien minuten hangen op een akkoord. Zonder `rm` lukte het direct.

## Wat deed je zelf goed
Ik keek verder dan de diff: `codeer` geldt voor alle bronnen, maar alleen `wordpress` haalt losse surrogaten uit de tekst. Een reproductie liet zien dat een titel met `\ud800` van Uit Dordrecht nu `lees_en_stuur` laat crashen met `UnicodeEncodeError`, waar het oude gedrag doorliep.

## Wat heb je onderweg zelf verbeterd
De reproductie draaide eerst zonder `PYTHONPATH=.` en vond het pakket niet. Daarna heb ik oud en nieuw gedrag naast elkaar gedraaid, zodat de bevinding een aangetoonde regressie is.

## Wat kan structureel beter in de opdracht
- Zet in de opdracht: "Verandert een gedeelde functie in `integratie/` (zoals de codering van de body), test dan elke bron (`wordpress`, `uitdordrecht`, `rijksoverheid`) met een veld vol tekens die de nieuwe codering niet aankan."
- Zet in de opdracht: "Maak een kopie in de scratchpad met `mkdir -p` en `rsync`, zonder `rm -rf`."
