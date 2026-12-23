# Installatie en beheer

Deze handleiding is voor wie de planner op een server installeert en bijwerkt. Ze groeit mee met de applicatie. De stappen voor installeren, bijwerken, de integratiecontainers en back-ups komen erbij zodra die onderdelen gebouwd zijn.

## Wat de server al moet hebben

De planner draait achter een gedeelde Traefik, naast andere applicaties op dezelfde server (ADR-013).

- Twee interne netwerken, eenmalig aangemaakt: `docker network create --internal dajaks_planner_voorkant` en `docker network create --internal --subnet 10.207.0.0/24 dajaks_planner_koppeling`. Voeg ze toe aan het netwerkbestand van de server. Traefik is op beide aangesloten, met alias `traefik` op `dajaks_planner_koppeling`.
- In `.env` staan `INSTALLATIE=dajaks_planner` en `KOPPELNET=10.207.0.0/24`. Het subnet mag niet botsen met andere netwerken op de server.
- De TLS-optie `modern@file` bestaat in de file provider van Traefik en is gelijk aan de optie `default`. Anders geeft een hergebruikte verbinding tussen sites op hetzelfde domein een 421.
- Het entrypoint `intern` (poort 8081, niet gepubliceerd) bestaat. De integratiecontainers bereiken de API alleen daarlangs.

## Databaserollen

De webapplicatie en de worker gebruiken elk een eigen databaserol met alleen de rechten die ze nodig hebben (ADR-006, ADR-007). `planner_web` mag het log lezen en aanvullen, `planner_taken` mag het ook opschonen. De eigenaar `planner` wordt alleen door `migrate` gebruikt.

- Zet in `.env` `DB_WEB_WACHTWOORD` en `DB_TAKEN_WACHTWOORD`, elk met `openssl rand -hex 32` (alleen letters en cijfers).
- Bij een lege database maakt `docker/db-init.sh` de rollen. Heeft de server al een database, voer dan na het bijwerken van `.env` eenmalig uit: `docker compose exec db sh /docker-entrypoint-initdb.d/rollen.sh`. Het script maakt ontbrekende rollen aan en zet de wachtwoorden opnieuw.
- Draai de rollen vóór de migratie. De migratie zet de rechten en stopt als een rol ontbreekt.

## Eerste beheerder en inloggen

Er is geen standaardwachtwoord. Maak de eerste beheerder met de naam van de persoon, bijvoorbeeld Bram:

```
docker compose exec web flask gebruiker uitnodigen Bram
```

De opdracht toont één link, 24 uur geldig en eenmalig te gebruiken. De database bewaart alleen de hash. Stuur de link alleen aan die persoon. Bestaat de naam al zonder ingestelde methode, dan vervangt de nieuwe link de oude. Een account dat al is ingesteld, weigert de opdracht.

Er zijn geen nieuwe instellingen, maar twee bestaande doen nu iets:

- `SECRET_KEY` ondertekent de sessiecookie. Wijzigen beëindigt alle sessies.
- `TOTP_SLEUTEL` versleutelt de TOTP-geheimen en bepaalt het geheim in een open uitnodiging. Kwijt of gewijzigd: niemand kan dan nog inloggen met wachtwoord en TOTP, en iedereen moet een herstellink krijgen. Herstellen komt met het accountbeheer (M1-05).

De cookie is `Secure` zodra `BASIS_URL` met `https://` begint. Inlogpogingen beperkt Traefik per IP-adres; de applicatie blokkeert een account 15 minuten na vijf mislukte pogingen. Alleen geslaagde inlogs en blokkades staan in het technische log.
