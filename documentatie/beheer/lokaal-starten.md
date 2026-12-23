# Lokaal starten

Deze pagina beschrijft hoe je de planner op je eigen machine draait, voor ontwikkeling en tests. De installatie op de server staat in `installatie.md` en komt met de uitrol.

## Wat je nodig hebt

- Docker met Compose.
- [uv](https://docs.astral.sh/uv/) voor Python 3.14 en de afhankelijkheden, alleen om de tests buiten Docker te draaien.

## `.env` invullen

1. Kopieer het voorbeeld en beperk de rechten: `cp .env.example .env && chmod 600 .env`.
2. Vul `SECRET_KEY`, `TOTP_SLEUTEL` en `POSTGRES_PASSWORD` in. De uitleg per variabele staat in `.env.example`.
   - `SECRET_KEY` en `POSTGRES_PASSWORD`: `openssl rand -hex 32`. Gebruik alleen letters en cijfers, want het wachtwoord komt in een database-URL.
   - `TOTP_SLEUTEL`: een Fernet-sleutel. Maak hem met `uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
3. De overige waarden in `.env.example` werken lokaal ongewijzigd.

Zet nooit een echte `.env` in git. De planner start niet als een verplichte waarde ontbreekt: de container stopt dan met een regel die de variabele noemt, zonder de waarde.

## Starten

```
docker compose -f compose.dev.yml up --build
```

Compose start `db`, voert de migraties uit met `migrate`, en start dan `web` en `worker`. Een eigen Traefik maakt de planner bereikbaar op `http://127.0.0.1:8080`, zonder TLS.

| Adres | Antwoord |
|-------|----------|
| `http://127.0.0.1:8080/` | Lege startpagina |
| `http://127.0.0.1:8080/health/live` | 200 zolang het proces draait |
| `http://127.0.0.1:8080/health/ready` | 200 als de database antwoordt en de migraties bij zijn; anders 503 met `niet gereed` |

Stop je `db`, dan blijft `web` draaien en geeft `/health/ready` 503. Na een codewijziging bouw je opnieuw met `docker compose -f compose.dev.yml up --build -d`.

## Tests en lint

De tests gebruiken een eigen database `planner_test` op de `db` uit de dev-compose. De testrun maakt die database aan en maakt hem bij elke test leeg. De databasenaam moet op `_test` eindigen, anders weigert de testrun.

```
set -a; . ./.env; set +a
export TEST_DATABASE_URL="postgresql+psycopg://planner:${POSTGRES_PASSWORD}@127.0.0.1:5432/planner_test"
uv run ruff check . && uv run ruff format --check .
uv run pytest
```

Bij elk pull request draait GitHub Actions dezelfde controles, met een wegwerpdatabase en zonder geheimen (`.github/workflows/test.yml`).
