# Terugblik Sentinel, tweede herreview #206

**Datum:** 2026-12-31
**Taak:** herreview vóór commit van het herstel van SEN-06 (test voor "stap 1 gebeurt eerst" op stand 3) en SEN-07 (tekst "geen 2xx met id"), worktree `dajaks_planner-206`

## Wat ging goed

De brief noemde de losse hersteldiff van 55 regels, de vorige punten en drie gerichte vragen. Daardoor bleef de toets klein: twee tests, één zin in docstring en ADR. De opzet voor mutanten uit de vorige review werkte opnieuw zonder aanpassing; zes runs (controle plus vijf mutanten) duurden samen ongeveer anderhalve minuut. De suite van het concepttestbestand bleef deze keer in de voorgrond (241 geslaagd, 0 overgeslagen, 13 seconden).

## Wat kon beter

Het testscript met de databasenaam staat als losse kopie in de scratchpad van elke agent. Een kopie en een vervanging van de naam per review is weinig werk, maar een script dat de naam als argument neemt, maakt die stap overbodig.

## Wat deed ik zelf goed

Ik draaide naast de mutant uit SEN-06 vier mutanten die elk één rij van het gedrag op stand 3 raken: een falende stap 1 die toch `onzeker` meldt, telt of de teller terugzet, en een gevonden concept dat toch `onzeker` wordt. Elke mutant faalt op een van de twee nieuwe tests, met de juiste melding. Ik controleerde ook dat de gestagede code alleen in de docstring afwijkt van de kopie uit de vorige review.

## Wat heb ik onderweg zelf verbeterd

Bij de vraag of de nieuwe zin klopt, las ik eerst alleen het deel tussen haakjes. Daarna las ik de hele zin tegen de nieuwe test op stand 3. Zo zag ik dat de zin als geheel ook een falende stap 1 op stand 3 lijkt te dekken, terwijl de code dan niets meldt (SEN-08, laag).

## Wat kan structureel beter in de opdracht of de afspraken

Een samenvattende zin in ADR of docstring werd twee keer bijgewerkt zonder dat iemand hem naast de tabel met gedrag per rij legde.

Zet in de opdracht: "Herschrijf je een samenvattende zin over gedrag in ADR of docstring, leg hem dan naast elke rij van de tabel in de ADR en noem de rij die hij niet dekt of tegenspreekt."
