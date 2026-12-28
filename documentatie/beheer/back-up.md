# Back-up en terugzetten

Back-ups vallen buiten de applicatie, zoals bij botenloodsbeheer op dezelfde server (ADR-006). De beheerder maakt ze, bewaart ze en zet ze terug. Alles wat de planner bewaart staat in de database `planner`; die back-up je met `pg_dump`. Voor het terugzetten heb je ook `.env` nodig.

## Wat je bewaart

| Wat | Waar | Waarom |
|-----|------|--------|
| De database | `pg_dump` van `planner` | Accounts, activiteiten, vaste gegevens en het log |
| `.env` | op de server | `TOTP_SLEUTEL` hoort bij de TOTP-geheimen in de database. Zonder die sleutel kan niemand met wachtwoord en TOTP nog inloggen en heeft iedereen een herstellink nodig. Ook de databasewachtwoorden en `SECRET_KEY` staan erin |

Bewaar `.env` apart van de dump en beperk de toegang tot beide: de dump bevat accounts, wachtwoordhashes en namen van organisatoren, `.env` bevat de geheimen. Zet geen van beide in git. Een back-up bevat ook gegevens die de opschoning al heeft verwijderd, tot hij zelf wordt verwijderd. Bewaar hem daarom niet langer dan nodig en stem de termijn af op de regeling van de server (de termijn voor de gegevens is 5 jaar, ADR-006).

## Een back-up maken

```sh
umask 077
mkdir -p back-up
docker compose exec -T db pg_dump -U planner -d planner --format=custom > back-up/planner-$(date +%F).dump
```

De dump staat in het formaat van `pg_restore`. Controleer hem: `docker compose exec -T db pg_restore --list < back-up/planner-<datum>.dump` toont de tabellen en eindigt zonder foutmelding. Maak vóór elke update een back-up (zie [bijwerken](bijwerken.md)). Voor een vaste frequentie draait de beheerder de drie regels als script vanuit cron op de host, vanuit de map met `docker-compose.yml`. Zet ze in een script en niet direct in de crontab: daar is `%` een speciaal teken, dus `$(date +%F)` mislukt.

## Terugzetten op een schone installatie

Voor een nieuwe server, of nadat het volume `dbdata` weg is. Je hebt `docker-compose.yml`, `docker/db-init.sh`, `.env` (dezelfde waarden als vóór de storing, zeker `TOTP_SLEUTEL`) en de dump. Volg [installatie](installatie.md) tot en met stap 2 en start dan alleen de database:

```sh
docker compose up -d --wait db
docker compose exec -T db pg_restore -U planner -d planner --no-owner --exit-on-error < back-up/planner-<datum>.dump
docker compose up -d
```

`db-init.sh` maakt bij de eerste start de rollen `planner`, `planner_web`, `planner_taken` en `planner_api`; een dump bevat geen rollen, wel de rechten van die rollen. Start `migrate`, `web`, `api` en `worker` pas na het terugzetten: de dump bevat de tabellen en de migratieversie. `docker compose up -d` voert daarna `migrate` uit; staat de dump op de huidige versie, dan verandert er niets.

Controleer het resultaat:

1. `docker compose ps` toont `web`, `worker` en `db` als `healthy`.
2. `curl -s https://planner.dajaks.nl/health/ready` geeft `{"status":"ok"}`.
3. Een beheerder logt in en opent `/status`: de migratieversie klopt en er staan geen waarschuwingen.

## Terugzetten over een bestaande database

Voor een database die er wel is maar onbruikbaar of verkeerd is. Stop eerst alles wat schrijft, zet de dump terug over de bestaande tabellen en start weer:

```sh
docker compose stop web worker
docker compose exec -T db pg_restore -U planner -d planner --clean --if-exists --no-owner --exit-on-error < back-up/planner-<datum>.dump
docker compose up -d
```

`--clean --if-exists` verwijdert eerst de bestaande objecten uit de dump. Gegevens van na de back-up gaan verloren.

## Een dump van een andere versie

Zet een dump terug met dezelfde versie van de planner als waarmee hij is gemaakt, of met een nieuwere. Een nieuwere versie voert bij `docker compose up -d` de ontbrekende migraties uit. Met een oudere versie stopt `migrate` met een melding over een onbekende revisie en start `web` niet. Wil je terug naar een oude versie, zet dan de dump van vóór de update terug (zie [bijwerken](bijwerken.md)).
