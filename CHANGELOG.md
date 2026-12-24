# Wijzigingen

Per versie de wijzigingen, gelijk aan de releasenotes op GitHub (https://github.com/reinoud/dajaksplanner/releases). De nieuwste versie staat bovenaan.

## Onuitgebracht

**Nieuw**
- Checklist en route voor de beoordeling van inloggen, sessies en rechten per rol door een mens, vóór de uitrol (#31): `documentatie/beheer/beoordeling-inloggen-en-rechten.md`, v0.1.0. Alleen documentatie; robottokens vallen erbuiten en krijgen een eigen beoordeling vóór de API live gaat.
- Waarschuwingen W1 tot en met W8 (#36): bij een botsing staat een waarschuwing als tekst met haar code bij het datumveld van de activiteit (na het opslaan) en in de kalender, voor de kijker ook; opslaan gaat altijd door. W1 open dag in een evenement (ook een geschat), vakantie of lang weekend; W2 gevorderdencursus in dezelfde week (maandag tot en met zondag) als een training of techniektraining; W3 cursus op de dag van een open dag; W4 24 december tot en met 1 januari; W5 techniektraining op vrijdag; W6 datum in een vakantie of lang weekend, behalve bij een idee van een vaste activiteit die niet overslaat; W7 datum na de laatst bekende vakantie, of geen vakantie bekend; W8 overlap met een wekelijkse tocht, een activiteit zonder tijd of van meer dagen telt als hele dag. Een cursus of training wordt per les getoetst, een activiteit van meer dagen per dag; rijen met herkomst `verwijderd` tellen niet mee. De kalender laadt alles in vijf queries, ook bij honderden activiteiten. Geen nieuwe route, migratie of logactie.
- Kalender en activiteiten (#35): iedereen met een account leest op `/kalender` 18 maanden vanaf de eerste van deze maand, als lijst per week, met activiteiten, vakanties, feestdagen, lange weekenden en wekelijkse tochten (geen evenementen en geen rijen met herkomst `verwijderd`). De status staat als tekst en als kleur; een cursus of training staat als vier lessen die dezelfde activiteit openen. Bewerker en beheerder voegen een eigen activiteit toe (een cursusdatum op de verkeerde weekdag geeft een melding bij het veld, 422), wijzigen een idee, zetten het op klaar en terug en verwijderen een eigen idee. Een activiteit met status klaar is alleen te lezen; een idee van een vaste activiteit kan niet weg. Elke wijziging met de hand aan zo'n idee zet `eigen_datum`, ook als de datum gelijk blijft: de taak `ideeen` laat het dan staan. Logacties `activiteit.toegevoegd`, `.gewijzigd`, `.status_gewijzigd` en `.verwijderd`.
- Planningslog (#35): bewerker en beheerder lezen op `/planningslog` de planningsacties, nieuwste 50 en bladeren per 50, met het filter **Vaste gegevens door bewerkers**; onder een activiteit staat haar log. De kijker krijgt 403. Migratie 0010 voegt `logregel.actor_rol` toe, de rol van het account bij het schrijven; regels van voor deze migratie hebben geen rol en vallen buiten het filter.
- Planregels (`app/planregels/`, #32): feestdagen en lange weekenden per jaar, de vormen `maanddag`, `relatief`, `reeks` en `datum`, overslaan van vakanties en lange weekenden, cursus- en trainingslessen en wekelijkse tochten in de zomertijd.
- Vaste activiteiten (#34): bewerker en beheerder leggen onder **Vaste activiteiten** terugkerende activiteiten vast met een vorm (`maanddag`, `relatief`, `reeks` of `datum`), soort, aantal dagen, tijden en de keuze om vakanties en lange weekenden over te slaan. De planner stelt elke vaste activiteit als idee voor, tot 18 maanden vooruit. Een meerdaagse activiteit heeft een begin- en einddatum. Een `relatief` rekent vanaf de berekende datum van de andere vaste activiteit, niet vanaf haar idee. Opslaan rekent de ideeën vanaf vandaag opnieuw uit; een idee met een eigen datum, een activiteit vanaf klaar en eerdere ideeën blijven staan. Verwijderen neemt de toekomstige ideeën zonder eigen datum mee en wordt geweigerd zolang een `relatief` van de activiteit afhangt. Logacties `vaste_activiteit.toegevoegd`, `.gewijzigd` en `.verwijderd` en `idee.aangevuld` (aantallen). Migratie 0009 maakt de tabellen `vaste_activiteit`, `vaste_activiteit_datum` en `activiteit` en geeft `planner_web` en `planner_taken` hun rechten.
- Vaste gegevens (#33): bewerker en beheerder voegen vakanties en evenementen toe, wijzigen en verwijderen ze en passen feestdagen aan; alleen de beheerder stelt wekelijkse tochten in. Een rij uit de import die je wijzigt of verwijdert, blijft bij een volgende lezing zoals ze is (herkomst `aangepast` of `verwijderd`). Elke wijziging komt als `vakantie.*`, `evenement.*`, `feestdag.*` of `tocht.*` in het log. Migratie 0008 maakt de tabellen en geeft `planner_web` en `planner_taken` hun rechten.
- De worker draait de taak `ideeen`: ze vult feestdagen (`feestdag.aangevuld`) en de ontbrekende ideeën van de vaste activiteiten (`idee.aangevuld`) aan tot 18 maanden vooruit.

**Gewijzigd**
- `app/planning.py`: een activiteit die tussen een weigering en het tonen van het scherm verdwijnt, geeft 404 in plaats van een foutpagina; `lees_pagina` in `app/beheer.py` is niet langer privé (#54).
- `log.Actor` heeft een optionele `rol`; `accounts.actor_van` vult haar. Een actor van soort taak, token of cli heeft geen rol (#35).
- `/status` waarschuwt als `TOTP_SLEUTEL` niet past bij opgeslagen TOTP-geheimen, met alleen het aantal accounts. Inloggen blijft ongewijzigd (#19).
- Opnieuw uitnodigen houdt de rol van het account. Een uitnodiging met een andere rol wordt geweigerd; de rol wijzigt alleen via de rolkeuze bij Alle accounts, met een logregel `gebruiker.rol_gewijzigd` (#22).
- `planner` is een gewone eigenaar zonder superuser, CREATEROLE en CREATEDB. Een aparte superuser `postgres`, met het nieuwe `DB_SUPERUSER_WACHTWOORD`, is alleen voor `docker/db-init.sh`. Een bestaand lokaal volume moet opnieuw worden gemaakt (zie `documentatie/beheer/lokaal-starten.md`). CI en tests loggen in als `postgres` (#28).

**Onderhoud**
- Dependabot stelt wekelijks, na een cooldown van 14 dagen, updates voor van Python-pakketten, GitHub-actions en de images op een digest (#27).
- De testworkflow faalt op een bekende kwetsbaarheid in `uv.lock` (`uv audit`). De imagescan volgt met #11.

## 0.1.0 (2026-12-24)

Eerste versie (milestone 1, basis): inloggen met wachtwoord en code of met een passkey, accounts en rollen, het technische log en de statuspagina. De versie is nog niet uitgerold en er zijn nog geen images; de uitrol volgt met #11. Er zijn nog geen activiteiten te plannen.

**Bekende beperkingen**
- Passkeys zijn getest met de virtuele authenticator van Chromium. Een echte passkey (Touch ID of telefoon) en Safari of Firefox zijn nog niet getest.
- Nog geen Dependabot en geen audit van afhankelijkheden in CI (#27). De migraties draaien als superuser (#28).

**Nieuw**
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
- Rollen en standaard geweigerd (`app/rollen.py`): na het laden van het account volgt één controle. De beheerder mag alles; bewerker en kijker alleen de endpoints in `BEWERKER_TOEGESTAAN` en `KIJKER_TOEGESTAAN`: de startpagina, uitloggen en Profiel. Een andere route, of een onbekende rol, geeft 403; een onbekend pad blijft 404. De rol komt bij elk verzoek uit de database, dus een rolwijziging geldt zonder nieuwe inlog.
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
- Passkeys (WebAuthn, `webauthn` 3.0.1): inloggen met één knop zonder naam (discoverable credential, user verification verplicht) naast wachtwoord met code, en een passkey kiezen bij de uitnodiging. De challenge staat 5 minuten en één keer geldig in de sessiecookie; elk gebruik staat als SHA-256 in `gebruikte_challenge`. Een geblokkeerd account (`actief` uit) logt ook met een passkey niet in; de wachtwoordblokkade na vijf pogingen blokkeert een passkey niet. `passkey.js` staat als los bestand, zonder inline script; zonder JavaScript werkt wachtwoord met code.
- Profiel (`/profiel`, voor beheerder, bewerker en kijker): een passkey of een wachtwoord met authenticator-app toevoegen, een methode intrekken. Minstens één volledige methode blijft, ook bij twee gelijktijdige verzoeken (`FOR UPDATE` op het account). Intrekken hoogt de sessieversie op: andere sessies eindigen, de eigen blijft. Toevoegen en intrekken vragen een inlog van maximaal 10 minuten oud, met dezelfde nieuwe-inlogstap als Accounts.
- Herstellen trekt ook de passkeys in; een account met alleen een passkey telt als account met een inlogmethode en als beheerder die kan inloggen.
- Nieuwe logcodes `gebruiker.methode_toegevoegd` en `gebruiker.methode_ingetrokken`, met alleen de soort methode; geen sleutels of credential-id's. Inloggen met een passkey logt `gebruiker.ingelogd` met `methode: passkey`.
- Nieuwe instelling `WEBAUTHN_RP_ID` (standaard de host uit `BASIS_URL`; anders de host of een domein daarboven). Wijzigen maakt bestaande passkeys onbruikbaar.
- Migratie `0007`: tabel `passkey`. `planner_web` mag lezen, toevoegen en verwijderen, en alleen `teller` en `laatst_gebruikt_op` bijwerken; `planner_taken` heeft geen toegang. Een passkey verdwijnt met het account; de opschoning raakt de tabel niet.
- Browsertests met de virtuele authenticator van Chromium, ook met user verification uit en zonder JavaScript. De browsertests draaien nu op `localhost`, omdat een passkey een domeinnaam vraagt.
