# Wijzigingen

Per versie de wijzigingen, gelijk aan de releasenotes op GitHub (https://github.com/reinoud/dajaksplanner/releases). De nieuwste versie staat bovenaan.

Er is nog geen release.

## Onuitgebracht

- Projectskelet: Flask met Gunicorn, SQLAlchemy en Alembic op Python 3.14, met een uv-lockbestand.
- `compose.dev.yml` met de containers `db`, `migrate`, `web` en `worker` en een eigen Traefik op `127.0.0.1:8080`.
- Configuratie uit de omgeving (`app/config.py`, `.env.example`). Een ontbrekende of ongeldige waarde stopt de start met een melding die de variabele noemt.
- Lege startpagina in de Dajaks-huisstijl, zonder inline script of style.
- Endpoints `/health/live` en `/health/ready`. `ready` geeft 503 met `niet gereed` zolang de database niet antwoordt of een migratie achterloopt.
- Een worker met `flask taken gezond` als healthcheck.
- GitHub Actions-workflow die ruff en pytest draait bij elk pull request, met een PostgreSQL-servicecontainer en zonder geheimen.
- Log: tabel `logregel`, alleen te schrijven via `app/domein/log.py`, in dezelfde transactie als de wijziging. Wachtwoord, TOTP-geheim, tokenwaarde en organisator komen alleen als "gewijzigd" in het log. Elke actiecode hoort bij precies één log: planning of technisch.
- Tabel `taakrun` voor de runs van de worker.
- Eigen databaserollen `planner_web` en `planner_taken`, aangemaakt door `docker/db-init.sh`, met de nieuwe variabelen `DB_WEB_WACHTWOORD` en `DB_TAKEN_WACHTWOORD`. `planner_web` mag logregels alleen toevoegen en lezen.
- Worker en opschoning: elke dag na `OPSCHOON_TIJDSTIP` (standaard 04:00) verwijdert de worker logregels en runs ouder dan 5 jaar en gebruikte challenges ouder dan 5 minuten, en logt de aantallen. Een advisory lock laat één run toe; een fout geeft een mislukte run met een vaste omschrijving en de lus draait door.
- De hartslag van de worker staat nu als één rij in `taakrun`; `flask taken gezond` leest hem uit de database. `planner_taken` mag daarvoor een run bijwerken, alleen op de kolommen die een run verandert.
- Tabel `gebruikte_challenge` voor het inloggen, met eigen rechten voor `planner_web` en `planner_taken`.
- Beheerhandleiding `documentatie/beheer/worker.md`.
- Eerste beheerder en inloggen: `flask gebruiker uitnodigen <naam>` maakt een beheerder en toont een eenmalige link (24 uur, alleen de hash in de database). Via die link kiest de gebruiker een wachtwoord (12 tot 128 tekens, argon2id) en koppelt een authenticator-app (TOTP, versleuteld opgeslagen). Er is geen standaardwachtwoord.
- Inloggen met naam, wachtwoord en code. Na vijf mislukte pogingen is het account 15 minuten geblokkeerd; een gebruikte TOTP-tijdstap werkt niet nog een keer. Sessie van 12 uur in een cookie met `Secure`, `HttpOnly` en `SameSite=Lax`, uitloggen met POST, CSRF-controle op elk formulier.
- Zonder inlog zijn alleen inloggen, de uitnodiging, `/health/*` en de statische bestanden open; elke andere pagina stuurt door naar `/inloggen`. De startpagina vraagt dus inlog.
- Tabellen `gebruiker` (met rol beheerder, bewerker of kijker) en `uitnodiging`, migratie `0004`. `planner_web` mag accounts lezen, toevoegen en wijzigen; `planner_taken` heeft geen toegang.
- Nieuwe logcode `gebruiker.vergrendeld`; `gebruiker.uitgenodigd` en `gebruiker.ingelogd` worden nu geschreven.
- Browsertests met Playwright voor uitnodiging, inloggen, foute code, blokkade en uitloggen.
- Rollen en standaard geweigerd (`app/rollen.py`): na het laden van het account volgt één controle. De beheerder mag alles; bewerker en kijker alleen de endpoints in `BEWERKER_TOEGESTAAN` en `KIJKER_TOEGESTAAN`, nu de startpagina en uitloggen. Een andere route, of een onbekende rol, geeft 403; een onbekend pad blijft 404. De rol komt bij elk verzoek uit de database, dus een rolwijziging geldt zonder nieuwe inlog.
- `flask gebruiker seed` maakt de verzonnen accounts Bram (beheerder), Wies (bewerker) en Kees (kijker) met elk een uitnodigingslink, om lokaal rollen te proberen. In productie weigert het commando.
- Accounts beheren (`/gebruikers`, alleen voor beheerders): uitnodigen met een rol (zonder voorkeur, de link staat één keer op het scherm), een rol wijzigen, blokkeren, deblokkeren, verwijderen en herstellen. Een herstel wist het wachtwoord en het TOTP-geheim, beëindigt de sessies en maakt een link die werkt als een uitnodiging. Elke handeling krijgt precies één logregel: `gebruiker.uitgenodigd`, `.rol_gewijzigd` (met oud en nieuw), `.geblokkeerd`, `.gedeblokkeerd`, `.verwijderd` en `.hersteld`.
- Een geblokkeerd account kan niet inloggen en zijn lopende sessie eindigt bij het volgende verzoek; inloggen geeft de gewone foutmelding.
- De laatste actieve beheerder blijft bestaan: een beheerder blokkeert, verwijdert of herstelt zijn eigen account niet, en de rol van de laatste beheerder die kan inloggen verandert niet. Alle accounts worden eerst vergrendeld (`FOR UPDATE`), zodat twee beheerders elkaar niet tegelijk bewerker kunnen maken; een racetest met twee verbindingen bewaakt dat.
- Elke accounthandeling vraagt een inlog van maximaal 10 minuten oud. Is hij ouder, dan volgt eerst een nieuwe inlog en daarna een bevestiging om de handeling uit te voeren.
- `flask gebruiker herstellen <naam>` herstelt een account vanaf de server, voor als geen beheerder meer kan inloggen.
- Migratie `0005`: kolom `gebruiker.actief` en het recht voor `planner_web` om accounts te verwijderen. `planner_taken` heeft nog steeds geen toegang tot accounts.
- Browsertest voor uitnodigen, rol wijzigen, blokkeren en herstellen, met een tweede browser voor het geblokkeerde account.
- Technisch log (`/log`) en statuspagina (`/status`, `/status.json`), alleen voor de beheerder. Het log toont de nieuwste 50 regels en bladert per 50. De status komt uit één functie en toont versies, migratieversie, hartslag, laatste opschoning en `CONCEPTEN_INGESCHAKELD`, met een waarschuwing bij een hartslag ouder dan 2 minuten, een mislukte opschoning of een afwijkende migratieversie. Geen geheimen of omgevingswaarden op de pagina.
- Nieuwe instelling `CONCEPTEN_INGESCHAKELD` (`aan` of `uit`, standaard `uit`). `TZ` geldt nu ook voor de webcontainer, voor de tijden in het log.
- Migratie `0006`: `planner_web` mag `taakrun` lezen, voor de statuspagina.
- Beheerhandleiding `documentatie/beheer/log-en-status.md`.
