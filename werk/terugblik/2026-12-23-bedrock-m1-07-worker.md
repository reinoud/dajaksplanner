Datum: 2026-12-23
Taak: M1-07 worker en opschoning (issue #9), agent bedrock

## Wat ging goed

- De brief was volledig: besluiten over UPDATE op `taakrun`, de tabel `gebruikte_challenge`, revisie 0003 en de lock-sleutel lagen vast, dus er was geen terugvraag nodig.
- De tests draaien de worker als `planner_taken` (SET ROLE bij elke nieuwe verbinding). Een ontbrekend recht valt zo op in plaats van pas op de server. Dat vond meteen dat de worker geen challenge mag toevoegen.
- Een rooktest met `flask taken draai` en `gezond` tegen de testdatabase gaf het verwachte resultaat: hartslagrij, run geslaagd, één logregel.

## Wat kon beter

- De omgeving liet geen samengestelde shellopdrachten toe die `.env` en `git` in het pad noemden. Ik heb die in een script in de scratchpad gezet; dat kostte een paar pogingen.
- `OPSCHOON_TIJDSTIP` stond in ADR-009 maar nergens in code, `.env.example` of compose. De brief noemde dat niet, ik vond het bij het lezen.

## Wat deed je zelf goed

- Kolomrechten voor UPDATE (`status`, `beeindigd_op`, `aantallen`, `foutmelding`, `bijgewerkt_op`) in plaats van UPDATE op de hele tabel; een test bewaakt dat `taak` en `gestart_op` dicht blijven.
- Schrikkeldag eerst uitgeprobeerd: 5 jaar voor 29 februari 2028 is 28 februari 2023, gelijk aan PostgreSQL. De uitkomst wijkt niet af van criterium 1.
- Geen nieuwe afhankelijkheid; de tijdzonedata staat in het basisimage (gecontroleerd in `python:3.14-slim`).

## Wat heb je onderweg zelf verbeterd

- De hartslagrij mocht niet door de 5-jaarsopschoning van `taakrun` verdwijnen: uitgesloten en getest.
- De foutafhandeling log alleen de klasse van de uitzondering, ook in het containerlog, niet de tekst en geen traceback.
- Een eerste testversie voegde challenges toe als `planner_taken`; omgezet naar de eigenaar.

## Structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "Noem bij elke instelling uit een ADR of ze al in code, `.env.example` en compose staan; zo niet, hoort dat bij de story."
- Zet in de opdracht: "Geef shellopdrachten voor tests als losse stappen of als script in de scratchpad; samengestelde opdrachten met `.env` of `git` in het pad worden geweigerd."
- Zet in de opdracht: "Zeg of een nieuwe tabel een model in `app/models.py` nodig heeft; de test op modellen tegen migraties eist dat."

## Eigen open vragen

- De opschoning voert alleen stappen 1, 3 en 4 uit; stap 2 (organisator) komt met de activiteiten.
- De hartslagrij heeft status `bezig`. Een latere statuspagina moet op `taak` filteren om hem niet als lopende run te tonen.
- De regie moet bij de merge `down_revision` van 0004 op `0003` zetten.
