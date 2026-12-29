# Terugblik: Sentinel, review stap A van M3-11 (repositorydeel, #98)

Datum: 2026-12-29. Taak: review vóór commit van U1 tot en met U4 uit het draaiboek M3-11.

## Wat ging goed

De opdracht noemde de toetspunten, de diff en wat ik niet moest draaien. `docker compose config --format json` met een verzonnen env-bestand gaf in één aanroep het bewijs voor U1, U2 en U3: geen dienst met `build`, de juiste images en `mem_limit` en `dns_opt` op beide integratiecontainers.

## Wat kon beter

`pyyaml` ontbrak in de systeem-Python; `--format json` loste dat op. De vraag naar "volgt met M3-11" noemde geen bestanden buiten de diff, waardoor `compose.dev.yml` alleen via grep boven kwam.

## Wat deed je zelf goed

Ik heb de proef vanaf `koppeling` naast de whitelist van het token gelegd (standaard `KOPPELNET`, `tokens.md`), zodat de verwachte 200 ook echt klopt voor een eenmalige container met een ander adres dan de dienst. Ook nagegaan dat `COMPOSE_FILE` uit stap 2 de `run` en `pull` zonder `-f` dekt.

## Wat heb je onderweg verbeterd

Na de mislukte YAML-lezing ben ik overgestapt op JSON-uitvoer van compose, zonder extra pakket.

## Wat kan structureel beter

Zet in de opdracht: "Draai `docker compose config --format json` met een verzonnen env-bestand en noem bij een grep op een oude term ook de bestanden buiten de diff, zoals `compose.dev.yml`."
