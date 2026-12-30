# Back-up en terugzetten

Back-ups vallen buiten de applicatie, zoals bij botenloodsbeheer op dezelfde server (ADR-006). De beheerder maakt ze, bewaart ze en zet ze terug. Alles wat de planner bewaart staat in de database `planner`. Voor het terugzetten heb je ook `.env` nodig.

## Wat je bewaart

| Wat | Waar | Waarom |
|-----|------|--------|
| De database | een `pg_dumpall --clean` van de container `db`, met gzip | Accounts, activiteiten, vaste gegevens, het log en de databaserollen |
| `.env` | op de server | `TOTP_SLEUTEL` hoort bij de TOTP-geheimen in de database. Zonder die sleutel kan niemand met wachtwoord en TOTP nog inloggen en heeft iedereen een herstellink nodig. Ook de databasewachtwoorden en `SECRET_KEY` staan erin |

Bewaar `.env` apart van de dump en beperk de toegang tot beide: de dump bevat accounts, wachtwoordhashes, de wachtwoordhashes van de databaserollen en namen van organisatoren (in de keuzelijst; een activiteit bewaart alleen het `wp_id`), `.env` bevat de geheimen. Zet geen van beide in git. Een back-up bevat ook gegevens die de opschoning al heeft verwijderd, tot hij zelf wordt verwijderd. Bewaar hem daarom niet langer dan nodig en stem de termijn af op de regeling van de server (de termijn voor de gegevens is 5 jaar, ADR-006).

## Een back-up maken

De server heeft een eigen back-upscript voor alle stacks. Het maakt elke dag per database-container een `pg_dumpall --clean`, comprimeert die met gzip en bewaart hem 14 dagen. De planner heeft daarom geen eigen script. Valt de container `db` van de planner buiten dat script, neem hem dan op; een tweede script ernaast is niet nodig.

Vóór een update maak je een extra back-up met de hand (zie [bijwerken](bijwerken.md)), vanuit de map met `docker-compose.yml`:

```sh
umask 077
mkdir -p back-up
docker compose exec -T db pg_dumpall -U postgres --clean | gzip > back-up/planner-$(date +%F).sql.gz
```

Controleer de dump: `gunzip -c back-up/planner-<datum>.sql.gz | tail -n 3` eindigt met `PostgreSQL database cluster dump complete`. Ontbreekt die regel, dan is de dump afgebroken.

Een `pg_dumpall` bevat alle databases van de container (`planner`, `postgres`, `template1`) en de rollen met hun wachtwoordhash. Bij het terugzetten krijgen de rollen dus de wachtwoorden van het moment van de dump. Zet daarom altijd terug met de `.env` van dat moment.

## Terugzetten op een schone installatie

Voor een nieuwe server, of nadat het volume `dbdata` weg is. Je hebt `docker-compose.yml`, `docker/db-init.sh`, `.env` (dezelfde waarden als bij de dump, zeker `TOTP_SLEUTEL` en de databasewachtwoorden) en de dump. Volg [installatie](installatie.md) tot en met stap 2 en start dan alleen de database:

```sh
docker compose up -d --wait db
gunzip -c back-up/planner-<datum>.sql.gz | docker compose exec -T db psql -U postgres -d postgres -q -o /dev/null
docker compose up -d
```

`db-init.sh` maakt bij de eerste start de rollen en een lege database `planner`. De dump verwijdert die en zet de rollen, de database en de rechten terug. Twee foutmeldingen zijn normaal en mogen blijven staan: `current user cannot be dropped` en `role "postgres" already exists`. De dump mag niet stoppen bij de eerste fout, dus zet geen `ON_ERROR_STOP`. Een andere `ERROR` is wel een probleem: zet dan niets in gebruik en zoek de oorzaak.

Start `migrate`, `web`, `api` en `worker` pas na het terugzetten: de dump bevat de tabellen en de migratieversie. `docker compose up -d` voert daarna `migrate` uit; staat de dump op de huidige versie, dan verandert er niets.

Controleer het resultaat:

1. `docker compose ps -a` toont `web`, `api`, `worker` en `db` als `healthy` en `migrate` als `Exited (0)`.
2. `curl -s https://planner.dajaks.nl/health/ready` geeft `{"status":"ok"}`.
3. Een beheerder logt in en opent `/status`: de migratieversie klopt en er staan geen waarschuwingen.

## Terugzetten over een bestaande database

Voor een database die er wel is maar onbruikbaar of verkeerd is. Stop eerst alles wat met de database verbindt, zet de dump terug en start weer:

```sh
docker compose stop web api worker
gunzip -c back-up/planner-<datum>.sql.gz | docker compose exec -T db psql -U postgres -d postgres -q -o /dev/null
docker compose up -d
```

De dump verwijdert eerst de database `planner` en zet hem daarna terug. Is er nog een verbinding open, dan weigert PostgreSQL de database te verwijderen; stop dan ook de container die nog verbindt. Gegevens van na de back-up gaan verloren. Dezelfde twee foutmeldingen als hierboven zijn normaal. Controleer het resultaat zoals hierboven.

## Een dump van een andere versie

Zet een dump terug met dezelfde versie van de planner als waarmee hij is gemaakt, of met een nieuwere. Een nieuwere versie voert bij `docker compose up -d` de ontbrekende migraties uit. Met een oudere versie stopt `migrate` met een melding over een onbekende revisie en start `web` niet. Wil je terug naar een oude versie, zet dan de dump van vóór de update terug (zie [bijwerken](bijwerken.md)).
