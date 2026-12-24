# Installatie en beheer

Deze handleiding is voor wie de planner op een server installeert en bijwerkt. Ze groeit mee met de applicatie. De stappen voor installeren, bijwerken, de integratiecontainers en back-ups komen erbij zodra die onderdelen gebouwd zijn.

## Wat de server al moet hebben

De planner draait achter een gedeelde Traefik, naast andere applicaties op dezelfde server (ADR-013).

- Twee interne netwerken, eenmalig aangemaakt: `docker network create --internal dajaks_planner_voorkant` en `docker network create --internal --subnet 10.207.0.0/24 dajaks_planner_koppeling`. Voeg ze toe aan het netwerkbestand van de server. Traefik is op beide aangesloten, met alias `traefik` op `dajaks_planner_koppeling`.
- In `.env` staan `INSTALLATIE=dajaks_planner` en `KOPPELNET=10.207.0.0/24`. Het subnet mag niet botsen met andere netwerken op de server.
- De TLS-optie `modern@file` bestaat in de file provider van Traefik en is gelijk aan de optie `default`. Anders geeft een hergebruikte verbinding tussen sites op hetzelfde domein een 421.
- Het entrypoint `intern` (poort 8081, niet gepubliceerd) bestaat. De integratiecontainers bereiken de API alleen daarlangs.

## Databaserollen

De webapplicatie en de worker gebruiken elk een eigen databaserol met alleen de rechten die ze nodig hebben (ADR-006, ADR-007). `planner_web` mag het log lezen en aanvullen, `planner_taken` mag het ook opschonen. De eigenaar `planner` is een gewone rol, geen superuser, en wordt alleen door `migrate` gebruikt. De superuser `postgres` is alleen voor `docker/db-init.sh`; alleen de dienst `db` krijgt zijn wachtwoord.

- Zet in `.env` `DB_SUPERUSER_WACHTWOORD`, `POSTGRES_PASSWORD` (de eigenaar `planner`), `DB_WEB_WACHTWOORD` en `DB_TAKEN_WACHTWOORD`, elk een eigen waarde met `openssl rand -hex 32` (alleen letters en cijfers).
- Bij een lege database maakt `docker/db-init.sh` de rollen. Heeft de server al een database, voer dan na het bijwerken van `.env` eenmalig uit: `docker compose exec db sh /docker-entrypoint-initdb.d/rollen.sh`. Het script maakt ontbrekende rollen aan, zet de wachtwoorden opnieuw en maakt `planner` eigenaar van de database. Een bestaand volume waarin `planner` de superuser is, kun je niet omzetten: PostgreSQL staat niet toe dat de rol waarmee het volume is gemaakt zijn superuserrecht verliest. Maak dan een nieuw volume en zet de gegevens over met `pg_dump`.
- Draai de rollen vóór de migratie. De migratie zet de rechten en stopt als een rol ontbreekt.

## Eerste beheerder en inloggen

Er is geen standaardwachtwoord. Maak de eerste beheerder met de naam van de persoon, bijvoorbeeld Bram:

```
docker compose exec web flask gebruiker uitnodigen Bram
```

De opdracht toont één link, 24 uur geldig en eenmalig te gebruiken. De database bewaart alleen de hash. Stuur de link alleen aan die persoon. Bestaat de naam al zonder ingestelde methode, dan vervangt de nieuwe link de oude. Een account dat al is ingesteld, weigert de opdracht: een beheerder herstelt het op het scherm Accounts, of u gebruikt `flask gebruiker herstellen` (zie hieronder).

Inloggen kan met een passkey of met wachtwoord en TOTP (ADR-001). Eén instelling bepaalt waaraan passkeys hangen, twee bestaande doen ook iets:

- `WEBAUTHN_RP_ID` is het domein waaraan passkeys hangen. Leeg betekent de host uit `BASIS_URL` (`planner.dajaks.nl`). Een andere waarde moet die host zijn of een domein daarboven, anders stopt de start met een melding. Wijzigen, of een andere domeinnaam voor de planner, maakt alle bestaande passkeys onbruikbaar: iedereen moet dan een nieuwe passkey toevoegen, of een herstellink krijgen als dat de enige methode was. Een passkey werkt alleen op https (of op `localhost`). Staat de instelling in `.env`, geef hem dan ook door in de compose van de installatie.

- `SECRET_KEY` ondertekent de sessiecookie. Wijzigen beëindigt alle sessies.
- `TOTP_SLEUTEL` versleutelt de TOTP-geheimen en bepaalt het geheim in een open uitnodiging. Kwijt of gewijzigd: niemand kan dan nog inloggen met wachtwoord en TOTP, en iedereen moet een herstellink krijgen. Herstel eerst een beheerder met de opdracht hieronder; die herstelt daarna de andere accounts op het scherm Accounts.

De cookie is `Secure` zodra `BASIS_URL` met `https://` begint. Inlogpogingen beperkt Traefik per IP-adres; de applicatie blokkeert een account 15 minuten na vijf mislukte pogingen. Alleen geslaagde inlogs en blokkades staan in het technische log.

### Een beheerder herstellen vanaf de server

Kan geen beheerder meer inloggen, dan herstelt iemand met servertoegang een beheerdersaccount:

```
docker compose exec web flask gebruiker herstellen Bram
```

De opdracht wist het wachtwoord, het TOTP-geheim en de passkeys van dat account, beëindigt zijn sessies en toont één link, 24 uur geldig en eenmalig, die werkt als een uitnodiging. De opdracht weigert een onbekende naam en een geblokkeerd account. Een beheerder heft een blokkade op het scherm Accounts op; is er geen beheerder meer die dat kan, maak dan met `flask gebruiker uitnodigen <nieuwe naam>` een nieuwe beheerder aan. De opdracht staat in het technische log als `gebruiker.hersteld` met de actor `cli`.

Accounts beheren gaat verder op het scherm Accounts (`/gebruikers`), alleen voor beheerders: uitnodigen, rol wijzigen, blokkeren, deblokkeren, verwijderen en herstellen. Elke handeling komt in het technische log. Een beheerder kan zijn eigen account niet blokkeren, verwijderen of herstellen, en de laatste actieve beheerder blijft altijd bestaan. Een handeling vraagt een inlog van maximaal 10 minuten oud.
