# Terugblik: M1-01 projectskelet, containers en health

Datum: 2026-12-23. Taak: issue #3, branch `feature/3-skelet`. Agent: bedrock.

## Wat ging goed

- De ADR's en het issue waren concreet genoeg om zonder vragen te bouwen. De vier acceptatiecriteria zijn elk met een test of een run aangetoond.
- Botenloodsbeheer als bron: `config.py`, het Dockerfile, de dev-Traefik en de health-route gingen met kleine aanpassingen over.
- De healthcheck in compose vond direct een typefout in `app/taken.py` (een verkeerde constante) die de eerste testrun nog niet raakte, omdat de tests toen nog niet draaiden.

## Wat kon beter

- Docker Desktop stond uit; ik heb hem zelf moeten starten. Daardoor liep de eerste poging met de digests vast.
- De opdracht noemde `docker compose -f compose.dev.yml up` zonder basisbestand. In botenloodsbeheer is `compose.dev.yml` een aanvulling op `docker-compose.yml`. Ik heb daarom een zelfstandig dev-bestand gemaakt en de productie-opbouw aan M1-09 gelaten. Dat had ik vooraf kunnen vragen.
- Gunicorn herstart workers die met een gewone afsluitcode stoppen. De eerste versie liet web dus eindeloos opnieuw proberen in plaats van te stoppen. Ik zag dat pas in de container. Een run zonder `--preload` had ik beter eerst kunnen lezen in de Gunicorn-documentatie.
- Een foreground `docker run` in een pijp naar `tail` bleef hangen en kostte een minuut.
- De opdracht `alembic downgrade` op de dev-database via compose werd door de omgeving geblokkeerd. De migratie op heen, terug en weer heen is daarom alleen in `planner_test` gedraaid (pytest), niet in de dev-compose.

## Wat deed je zelf goed

- `TEST_DATABASE_URL` moet op `_test` eindigen, anders weigert de testrun. Zo kan de test die het schema leegmaakt nooit de dev-database wissen.
- De foutmelding bij een ontbrekende of ongeldige waarde noemt de variabele en nooit de waarde. Een test controleert dat voor de geheimen.
- `.dockerignore` sluit `OVERDRACHT.md` en `referentie/` uit het buildcontext uit.
- De `.env` is met een script gemaakt (mode 0600) en nooit getoond.

## Wat heb je onderweg verbeterd

- `--preload` en `--no-control-socket` in het Dockerfile, zodat een configuratiefout de container stopt met één regel.
- Naamconflict: `from app import taken` gaf de Click-groep in plaats van de module. De groep heet nu `groep`.
- `pythonpath` in `pyproject.toml` en `psycopg[binary]` in de dev-groep, zodat de tests zonder libpq op de machine of in CI draaien. Het productie-image gebruikt nog steeds `libpq5` uit Debian.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Noem bij elk compose-bestand of het zelfstandig moet starten of een aanvulling is op een basisbestand, en of de productie-opbouw bij deze story hoort."

Zet in de opdracht: "Meld of Docker draait en of een mutatie op de dev-database (zoals een downgrade) is toegestaan, of dat de migratietest op een aparte testdatabase volstaat."
