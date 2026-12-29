Datum: 2026-12-29
Taak: review van de README-architectuur en de schermen (branch `feature/readme-architectuur`, Sentinel)

## Wat ging goed

- Het script draaide in één keer met de opdracht uit `lokaal-starten.md`. Een kopie in de scratchpad gaf vijf PNG's die byte voor byte gelijk zijn aan de gestagede. Een tweede run in de werkmap liet `git diff --stat` leeg.
- `minlag/mermaid-cli` renderde het diagram zonder fout; de weergave klopt met `docker-compose.yml` en ADR-013.
- `pytest --collect-only` op `tests/e2e` vindt het script niet (30 tests, 0 treffers op `screenshots`).

## Wat kon beter

- De eerste rendering faalde op een optie (`-w`) die deze versie van mermaid-cli niet kent. Eerst `--help` lezen had een run gescheeld.
- De vergelijking van namen kon alleen tegen `tests/` en `app/`. Of activiteiten als "Toertocht Biesbosch" of commissies als "Toercommissie" toevallig echt bestaan, kan ik zonder `OVERDRACHT.md` niet nagaan.

## Wat deed je zelf goed

- De eerste run schreef naar een kopie in de scratchpad (`parents[2]` wijst daar naar een eigen map), zodat de werkmap niet veranderde. Pas daarna draaide de letterlijke opdracht in de werkmap, met `git diff --stat` als controle.
- Elke PNG bekeken en de alt-teksten ernaast gelegd, niet alleen de hashes vergeleken.
- Issue #145 opgezocht om te zien of de verwijzing in de README klopt.

## Wat heb je onderweg zelf verbeterd

- Na de mislukte rendering `-w` vervangen door `-s 2`.
- De grep op gedachtestreepjes beperkt tot toegevoegde regels, zodat bestaande tekst en Python-aftrekkingen geen ruis gaven.

## Wat kan structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "Een script dat bestanden in de repository schrijft, draait de reviewer eerst op een kopie in de scratchpad met dezelfde mapdiepte, en daarna één keer in de werkmap met `git diff --stat` als controle."
- Zet in de opdracht: "Geef bij verzonnen testdata een lijst van namen die al in `tests/` staan; nieuwe namen (activiteiten, commissies, plaatsen) legt de regie aan de stakeholder voor, omdat de reviewer `OVERDRACHT.md` niet mag lezen."
- Zet in de opdracht: "Het image `minlag/mermaid-cli` staat nu lokaal; render een Mermaid-diagram ermee met `-s 2` (geen `-w`)."
