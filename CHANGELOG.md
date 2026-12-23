# Wijzigingen

Per versie de wijzigingen, gelijk aan de releasenotes op GitHub (https://github.com/reinoud/dajaksplanner/releases). De nieuwste versie staat bovenaan.

Er is nog geen release.

## Onuitgebracht

- Projectskelet: Flask met Gunicorn, SQLAlchemy en Alembic op Python 3.14, met een uv-lockbestand.
- `compose.dev.yml` met de containers `db`, `migrate`, `web` en `worker` en een eigen Traefik op `127.0.0.1:8080`.
- Configuratie uit de omgeving (`app/config.py`, `.env.example`). Een ontbrekende of ongeldige waarde stopt de start met een melding die de variabele noemt.
- Lege startpagina in de Dajaks-huisstijl, zonder inline script of style.
- Endpoints `/health/live` en `/health/ready`. `ready` geeft 503 met `niet gereed` zolang de database niet antwoordt of een migratie achterloopt.
- Een worker die een hartslag bijhoudt, met `flask taken gezond` als healthcheck.
- GitHub Actions-workflow die ruff en pytest draait bij elk pull request, met een PostgreSQL-servicecontainer en zonder geheimen.
- Log: tabel `logregel`, alleen te schrijven via `app/domein/log.py`, in dezelfde transactie als de wijziging. Wachtwoord, TOTP-geheim, tokenwaarde en organisator komen alleen als "gewijzigd" in het log. Elke actiecode hoort bij precies één log: planning of technisch.
- Tabel `taakrun` voor de runs van de worker.
- Eigen databaserollen `planner_web` en `planner_taken`, aangemaakt door `docker/db-init.sh`, met de nieuwe variabelen `DB_WEB_WACHTWOORD` en `DB_TAKEN_WACHTWOORD`. `planner_web` mag logregels alleen toevoegen en lezen.
