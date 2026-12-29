# Lokaal starten

Deze pagina beschrijft hoe je de planner op je eigen machine draait, voor ontwikkeling en tests. De installatie op de server staat in `installatie.md`, met `docker-compose.yml` als productie-opbouw; `compose.dev.yml` is alleen voor lokaal werk.

## Wat je nodig hebt

- Docker met Compose.
- [uv](https://docs.astral.sh/uv/) voor Python 3.14 en de afhankelijkheden, alleen om de tests buiten Docker te draaien.

## `.env` invullen

1. Kopieer het voorbeeld en beperk de rechten: `cp .env.example .env && chmod 600 .env`.
2. Vul `SECRET_KEY`, `TOTP_SLEUTEL`, `DB_SUPERUSER_WACHTWOORD`, `POSTGRES_PASSWORD`, `DB_WEB_WACHTWOORD`, `DB_TAKEN_WACHTWOORD`, `DB_API_WACHTWOORD` en `API_PROXY_GEHEIM` in. De uitleg per variabele staat in `.env.example`.
   - `SECRET_KEY`, `API_PROXY_GEHEIM` en de vijf databasewachtwoorden: `openssl rand -hex 32`, elk een eigen waarde. Gebruik voor de wachtwoorden alleen letters en cijfers, want ze komen in een database-URL.
   - `TOTP_SLEUTEL`: een Fernet-sleutel. Maak hem met `uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`.
3. De overige waarden in `.env.example` werken lokaal ongewijzigd. Een passkey probeer je op `http://localhost:8080`, niet op `127.0.0.1`: een passkey vraagt een domeinnaam, en `localhost` telt als veilig zonder https. Laat `WEBAUTHN_RP_ID` leeg.

Zet nooit een echte `.env` in git. De planner start niet als een verplichte waarde ontbreekt: de container stopt dan met een regel die de variabele noemt, zonder de waarde.

## Starten

```
docker compose -f compose.dev.yml up --build
```

Bij een lege database maakt `db` de rollen `planner` (eigenaar van de database, voor `migrate`), `planner_web` (voor `web`), `planner_taken` (voor `worker`) en `planner_api` (voor `api`) met `docker/db-init.sh`. Dat script draait als superuser `postgres`; alleen `db` krijgt zijn wachtwoord. `planner` is een gewone rol zonder superuser. De rechten van de andere rollen zet de migratie. Compose start `db`, voert de migraties uit met `migrate`, en start dan `web`, `api` en `worker`. Een eigen Traefik maakt de planner bereikbaar op `http://127.0.0.1:8080`, zonder TLS. De API staat daar niet: `http://127.0.0.1:8080/api/v1/ik` geeft 404. Hij antwoordt alleen op het entrypoint `intern` (8081, niet gepubliceerd) en vanaf het netwerk `koppeling`; de integratiecontainers doen dat lokaal onder het profiel `integratie` (`integratiecontainers.md`); op de server staan ze in `installatie.md`. De proeven staan in `tests/proxy/draai.sh`.

| Adres | Antwoord |
|-------|----------|
| `http://127.0.0.1:8080/` | Stuurt door naar `/inloggen` zolang je niet bent ingelogd; maak een account met `flask gebruiker uitnodigen` (zie `installatie.md`) |
| `http://127.0.0.1:8080/health/live` | 200 zolang het proces draait |
| `http://127.0.0.1:8080/health/ready` | 200 als de database antwoordt en de migraties bij zijn; anders 503 met `niet gereed` |

Stop je `db`, dan blijft `web` draaien en geeft `/health/ready` 503. Na een codewijziging bouw je opnieuw met `docker compose -f compose.dev.yml up --build -d`.

## Accounts met elke rol aanmaken

Om de rollen te proberen maakt `seed` drie accounts met verzonnen namen: Bram (beheerder), Wies (bewerker) en Kees (kijker). Elk krijgt een uitnodigingslink van 24 uur; open die en stel een passkey of een wachtwoord met authenticator-app in, zoals de handleiding beschrijft.

```
docker compose -f compose.dev.yml exec web flask gebruiker seed
```

Een naam met een ingesteld account wordt overgeslagen met een melding; de andere gaan door. Een naam zonder ingestelde inlogmethode krijgt een nieuwe link en de rol uit de lijst. In productie (`APP_OMGEVING=productie`) weigert het commando. Als Kees kun je nu de startpagina openen en uitloggen. Open als Kees `/gebruikers` of `/status` om het 403 te proeven (zie `log-en-status.md`). Als Bram open je het scherm Accounts met de link Accounts bovenaan.

## Rollen in een bestaand volume

Het init-script draait alleen bij een lege database. Wijzig je een wachtwoord, zet dan de nieuwe waarde in `.env` en draai:

```
docker compose -f compose.dev.yml up -d db
docker compose -f compose.dev.yml exec db sh /docker-entrypoint-initdb.d/rollen.sh
docker compose -f compose.dev.yml up -d
```

Het script maakt ontbrekende rollen aan en zet de wachtwoorden opnieuw. Daarna voert `migrate` de rechten door.

### Volume van voor M2-02

In een oud volume is `planner` de superuser waarmee het volume is gemaakt. PostgreSQL laat die rol zijn superuserrecht niet verliezen, dus omzetten kan niet. Zet `DB_SUPERUSER_WACHTWOORD` in `.env` en maak het volume opnieuw. De dump bevat accounts en wachtwoordhashes: zet hem buiten de repository en verwijder hem daarna. `db` start eerst alleen, zodat `migrate` niet botst met de dump.

```
docker compose -f compose.dev.yml exec -T db pg_dump -U planner planner > ~/planner-dump.sql
docker compose -f compose.dev.yml down -v
docker compose -f compose.dev.yml up -d db
docker compose -f compose.dev.yml exec -T db psql -U planner -d planner -v ON_ERROR_STOP=1 < ~/planner-dump.sql
docker compose -f compose.dev.yml up -d
rm ~/planner-dump.sql
```

Zet `TEST_DATABASE_URL` op gebruiker `postgres` met `DB_SUPERUSER_WACHTWOORD`.

Controleer de afscherming van het log met `docker compose -f compose.dev.yml exec db psql -U planner_web -d planner -c "DELETE FROM logregel"`. Binnen de container is geen wachtwoord nodig. Het antwoord is `permission denied for table logregel`.

## Tests en lint

De tests gebruiken een eigen database `planner_test` op de `db` uit de dev-compose. De testrun maakt die database aan, maakt de rollen `planner_web`, `planner_taken` en `planner_api` aan als ze ontbreken (zonder wachtwoord; de tests gebruiken `SET ROLE`) en maakt de database bij elke test leeg. De gebruiker in `TEST_DATABASE_URL` moet daarvoor superuser zijn: dat is `postgres` in de dev-compose. De migratietests maken daarnaast een gewone rol `planner_eigenaar_test` die de testdatabase tijdelijk bezit, om te bewijzen dat elke migratie werkt zonder superuser. De databasenaam moet op `_test` eindigen, anders weigert de testrun.

```
set -a; . ./.env; set +a
export TEST_DATABASE_URL="postgresql+psycopg://postgres:${DB_SUPERUSER_WACHTWOORD}@127.0.0.1:5432/planner_test"
uv run ruff check . && uv run ruff format --check .
uv run playwright install chromium   # eenmalig, voor de browsertests in tests/e2e
uv run pytest
```

Bij elk pull request draait GitHub Actions dezelfde controles, met een wegwerpdatabase en zonder geheimen (`.github/workflows/test.yml`).

## Schermen voor de README

De schermafbeeldingen in `documentatie/afbeeldingen/` (gebruikt door `README.md`) maakt `tests/e2e/screenshots_readme.py`. Het script zaait een testdatabase met verzonnen planning (Bram, Wies en Kees, een toertocht in de Kerstvakantie), zet de klok vast op 1 december 2026 en schrijft vijf PNG's: de kalender, het dashboard, een activiteit met waarschuwingen, `/status` en de kalender op 360 px. Het bestand heet niet `test_...`, dus de gewone suite draait het niet.

```
set -a; . ./.env; set +a
export TEST_DATABASE_URL="postgresql+psycopg://postgres:${DB_SUPERUSER_WACHTWOORD}@127.0.0.1:5432/planner_readme_test"
uv run env PYTHONPATH=.:tests pytest -p conftest -p e2e.conftest -p no:cacheprovider tests/e2e/screenshots_readme.py
```

De database moet op `_test` eindigen en wordt bij elke run leeggemaakt; gebruik nooit de database van de dev-compose. Twee runs geven dezelfde bestanden, op de machine waar ze draaien; een ander lettertype of een andere Postgres-versie (die staat op `/status`) kan een pixel of een regel verschuiven. Houd elk bestand onder 300 kB. Kijk de schermen na voor je ze commit: ze staan in een openbare repository.
