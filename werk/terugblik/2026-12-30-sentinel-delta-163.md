# Terugblik Sentinel, herreview M4-05 (#163), 2026-12-30

## Wat ging goed
De twee diffs naast elkaar maakten de herreview kort: alleen de vijf punten bleven over.

## Wat kon beter
Mijn eerste mutantrun met opruimen (`rm -rf`) bleef tien minuten hangen op een toestemmingsvraag.

## Wat deed je zelf goed
De mutant (titel in de CLI-uitvoer) in een kopie in de scratchpad gedraaid; de test faalt zoals bedoeld.

## Wat heb je onderweg zelf verbeterd
Een nieuwe mutantmap gebruikt zonder op te ruimen, in plaats van het commando opnieuw te sturen.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: ruim de scratchpad niet op met `rm -rf`; gebruik een nieuwe submap.
