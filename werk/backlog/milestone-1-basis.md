# Backlog milestone 1: basis

**Project:** Dajaks jaarplanner
**Versie:** v0.4.1
**Datum:** 2026-12-23
**Opgesteld door:** apex
**Status:** afgestemd met de stakeholder op 2026-12-23; issues in GitHub-milestone 1

## 1. Doel en definition of done

Milestone 1 levert een lege maar veilige planner. Hij draait lokaal; de uitrol op de server is een latere milestone. Een beheerder maakt accounts aan en kent rollen toe, elke gebruiker logt in met een passkey of met wachtwoord en TOTP, en elke wijziging staat in het log. Er zijn nog geen activiteiten.

De milestone is af als:

- [x] stories M1-01 tot en met M1-08 gemerged zijn op `main`, elk issue gesloten met commit, test en bewijs;
- [x] de volledige suite (pytest en Playwright) slaagt, met het aantal overgeslagen tests genoemd (344 geslaagd, 0 overgeslagen, 2026-12-24); E2E met de virtuele passkey en `pyotp`, happy en unhappy flow (overlay §7);
- [x] de test op `app.url_map` voor elke route 403 geeft als kijker en bewerker, behalve voor de bewust geopende routes (ADR-015);
- [x] aegis de statische analyse na de milestone heeft gedaan en de bevindingen in issues staan (overlay §7; `werk/review/2026-12-24-aegis-milestone-1.md`, #27 en #28);
- [x] `README.md`, `documentatie/gebruikers/handleiding.md` (inloggen, Profiel, accounts) en `documentatie/beheer/` (installeren, eerste beheerder) bijgewerkt zijn (overlay §4); bijwerken en back-ups op de server volgen met M1-09 (#11), dat naar een latere milestone ging;
- [x] (akkoord stakeholder 2026-12-24) `CHANGELOG.md` een paragraaf `## 0.1.0 (<datum>)` heeft die gelijk is aan de releasenotes;
- [ ] (stakeholder) een mens inloggen en rechten heeft beoordeeld, als dat vóór gebruik door anderen moet (ADR-001, overlay §7).

## 2. Stories in bouwvolgorde

Issues: M1-01 is #3, M1-02 #4, M1-03 #5, M1-04 #6, M1-05 #7, M1-06 #8, M1-07 #9, M1-08 #10 (milestone M1 Basis); M1-09 is #11, zonder milestone.

Alle testdata gebruikt verzonnen namen, zoals beheerder Bram, bewerker Wies en kijker Kees. Code uit botenloodsbeheer mag over (EUPL-1.2).

### M1-01 Projectskelet, containers en health

**Label:** `taak` · **Aegis:** nee
**Story:** Als ontwikkelaar wil ik een compose met `db`, `migrate`, `web` en `worker` en een lege startpagina, zodat elke volgende story een werkende basis heeft.
**ADR's:** 002 (`ADR-002-frontend.md`), 009 (`ADR-009-configuratie.md`), 010 (`ADR-010-status-en-health.md`), 011 (`ADR-011-bibliotheken.md`), 013 (`ADR-013-traefik.md`)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een volledige `.env` | `docker compose -f compose.dev.yml up` | Alle containers gezond; `/health/live` en `/health/ready` geven 200 via 127.0.0.1:8080 |
| 2 | `SECRET_KEY` ontbreekt | `web` start | `web` stopt met een melding die de variabele noemt, niet de waarde |
| 3 | De database loopt een migratie achter | `GET /health/ready` | 503 met alleen `niet gereed` |
| 4 | Elke migratie | upgrade, downgrade, upgrade | Slaagt zonder fout |

**Impact:** code (skelet, `config.py`, `.env.example`, basislayout in de Dajaks-basis zonder inline script of style), datamodel (Alembic-basis), uitrol (images op `python:3.14-slim`, uv-lockbestand).
**Testplan:** pytest op `config.py` (ontbrekende en ongeldige waarden) en op health; migratietest heen en terug; ruff. Een workflow in GitHub Actions draait ruff en pytest bij elk pull request, zonder geheimen.
**Route:** `cp .env.example .env`, vul de geheimen, start de dev-compose, open `http://127.0.0.1:8080/health/ready`, stop `db` en zie `web` blijven draaien.

### M1-02 Log en databaserollen

**Label:** `taak` · **Aegis:** ja (databaserechten)
**Story:** Als beheerder wil ik dat elke wijziging in dezelfde transactie een logregel krijgt, zodat ik later kan nagaan wie wat deed.
**ADR's:** 006 (`ADR-006-log-en-opschonen.md`), 007 (`ADR-007-achtergrondtaken.md`), 009

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een domeinfunctie die iets wijzigt | Ze slaagt | Precies één `logregel` met actor, actie, verwijzingen en oud en nieuw |
| 2 | De wijziging faalt na het schrijven van de logregel | Rollback | Geen wijziging en geen logregel |
| 3 | Gegevens met `wachtwoord`, `totp_geheim` of `organisator` | Log schrijven | Alleen "gewijzigd" voor die velden |
| 4 | Rol `planner_web` | `UPDATE` of `DELETE` op `logregel` | Database weigert |
| 5 | Een actiecode | Unittest | Hoort bij precies één log, planning of technisch |

**Impact:** datamodel (`logregel`, `taakrun`), security (rollen `planner_web` en `planner_taken` met minimale rechten), code (`domein/log`).
**Testplan:** pytest op schrijven, rollback, verboden velden en rechten per rol, tegen PostgreSQL; de test die per wijzigende domeinfunctie een logregel eist.
**Route:** maak met de CLI het eerste account (M1-03) en bekijk de logregel met `psql`; probeer als `planner_web` een `DELETE` en zie de weigering.

### M1-03 Eerste beheerder en inloggen met wachtwoord en TOTP

**Label:** `feature` · **Aegis:** ja
**Story:** Als eerste beheerder wil ik via een uitnodigingslink een wachtwoord en TOTP instellen en daarmee inloggen, zodat de planner zonder standaardwachtwoord in gebruik gaat.
**ADR's:** 001 (`ADR-001-inloggen.md`), 002, 013, 015 (`ADR-015-rollen.md`)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een lege database | `flask gebruiker uitnodigen Bram` | Account met rol beheerder en één link; database bewaart alleen de hash |
| 2 | Een geldige link | Bram kiest een wachtwoord van 12 tekens en bevestigt een TOTP-code | Methode ingesteld, link verbruikt, Bram is ingelogd |
| 3 | Een gebruikte of 24 uur oude link | Openen | Dezelfde foutmelding als bij een onbekende link |
| 4 | Een wachtwoord van 11 tekens, of gelijk aan de naam | Opslaan | Geweigerd met uitleg bij het veld |
| 5 | Vijf mislukte pogingen | Zesde poging met het juiste wachtwoord en de juiste code | Geweigerd tot 15 minuten voorbij zijn; zelfde melding |
| 6 | Een onbekende naam | Inloggen | Zelfde melding en vergelijkbare duur (er wordt een hash doorgerekend) |
| 7 | Een TOTP-code uit de laatst gebruikte tijdstap | Opnieuw inloggen | Geweigerd |
| 8 | Ingelogd | Uitloggen (POST) | Cookie weg; volgende pagina vraagt inlog |
| 9 | Een sessie van 12 uur oud | Een pagina openen | Inlogscherm |

**Impact:** datamodel (`gebruiker` met rol en sessieversie, uitnodiging, TOTP-geheim versleuteld met `TOTP_SLEUTEL`), security (argon2id, cookie `Secure`, `HttpOnly`, `SameSite=Lax`, CSRF), code (CLI, routes `/inloggen`, `/uitnodiging/<code>`, `/uitloggen`). Open zonder inlog: alleen inloggen, uitnodiging en health. Logregels `gebruiker.uitgenodigd` en `gebruiker.ingelogd` in het technische log (zie open vraag 5).
**Testplan:** pytest per criterium; Playwright met `pyotp` en een testgeheim: uitnodiging, inloggen, foute code, blokkade, uitloggen.
**Route:** voer de CLI uit, open de link, scan de QR-code met een authenticator-app, log uit en log weer in; probeer zes keer een fout wachtwoord.

### M1-04 Rollen en standaard geweigerd

**Label:** `feature` · **Aegis:** ja
**Story:** Als beheerder wil ik dat elke route dicht is voor bewerker en kijker tot hij bewust in hun lijst staat, zodat een vergeten route geen gat wordt.
**ADR's:** 015, 001

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Elke route in `app.url_map` buiten de lijsten | Elke methode als kijker en als bewerker | 403 |
| 2 | Elk endpoint in `KIJKER_TOEGESTAAN` of `BEWERKER_TOEGESTAAN` | Test | Het endpoint bestaat; `BEWERKER_TOEGESTAAN` bevat de kijkerslijst |
| 3 | Een account met een onbekende rol in de database | Elk verzoek | 403 |
| 4 | Kees is ingelogd als kijker | Een beheerder maakt hem bewerker | Het volgende verzoek gebruikt de nieuwe rol; de rol staat niet in de cookie |
| 5 | Niet ingelogd | Een beschermde route | Doorverwijzing naar inloggen |

**Impact:** code (één controle na het laden van het account), datamodel (check op `gebruiker.rol`, geen standaardwaarde), security. In M1 staan in de kijkerslijst alleen de startpagina, Profiel en uitloggen.
**Testplan:** de twee tests uit ADR-015; pytest op onbekende rol en rolwijziging zonder nieuwe inlog.
**Route:** maak met het seedscript in `ontwikkeling` (open vraag 8) een kijker, log in, open `/gebruikers` en `/status`: 403.

### M1-05 Accounts beheren en herstellen

**Label:** `feature` · **Aegis:** ja
**Story:** Als beheerder wil ik accounts uitnodigen, een rol wijzigen, blokkeren, verwijderen en herstellen, zodat ik de toegang zonder servertoegang regel.
**ADR's:** 001, 006, 015

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Bram, ingelogd binnen 10 minuten | Wies uitnodigen; de rol heeft geen voorkeuze | Link één keer getoond; logregel `gebruiker.uitgenodigd` met rol |
| 2 | Bram, ingelogd langer dan 10 minuten geleden | Uitnodigen, rol wijzigen, blokkeren, verwijderen of herstellen | Eerst opnieuw inloggen; daarna gaat de handeling door na één bevestiging |
| 3 | Bram is de enige actieve beheerder | Zichzelf bewerker maken, blokkeren of verwijderen | Geweigerd met uitleg |
| 4 | Twee beheerders | Ze maken elkaar tegelijk bewerker | Er blijft één actieve beheerder (racetest met `FOR UPDATE`) |
| 5 | Wies is geblokkeerd | Wies doet een verzoek met haar lopende sessie | Sessie beëindigd; inloggen geeft de gewone foutmelding |
| 6 | Bram maakt een herstellink voor Wies | De link wordt gemaakt | Haar passkeys, wachtwoord, TOTP-geheim en sessies zijn ingetrokken; de link werkt zoals een uitnodiging |
| 7 | Bram | Herstellink voor zichzelf | Geweigerd |
| 8 | Wies, bewerker | POST op een accountroute | 403 |

**Impact:** code (scherm `/gebruikers`, routes per handeling), datamodel (`actief`, ophogen sessieversie), security (laatste beheerder, recente inlog). Logregels `gebruiker.rol_gewijzigd` met `[oud, nieuw]`, `.geblokkeerd`, `.gedeblokkeerd`, `.verwijderd`, `.hersteld`. CLI `flask gebruiker herstellen <naam>` als noodweg (ADR-001). Na een nieuwe inlog bevestigt de beheerder de handeling met **Uitvoeren** (criterium 2).
**Testplan:** pytest per criterium, racetest met twee verbindingen; Playwright: uitnodigen, rol wijzigen, herstel en daarna opnieuw instellen.
**Route:** log in als Bram, nodig Wies en Kees uit, maak Kees bewerker, blokkeer Wies in een tweede browser terwijl zij is ingelogd, herstel haar.

### M1-06 Passkeys en eigen inlogmethodes in Profiel

**Label:** `feature` · **Aegis:** ja
**Story:** Als gebruiker wil ik inloggen met een passkey en in Profiel mijn methodes toevoegen en intrekken, zodat ik de veiligste methode kies die bij mij past.
**ADR's:** 001, 002, 006, 015

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een geldige uitnodiging | Passkey kiezen, met user verification | Passkey geregistreerd op `WEBAUTHN_RP_ID`; ingelogd |
| 2 | Een geregistreerde passkey | Inloggen met passkey | Ingelogd, ook als de wachtwoordinlog voor dit account geblokkeerd is |
| 3 | Een challenge die al gebruikt is of ouder dan 5 minuten | Antwoord versturen | Geweigerd |
| 4 | Een authenticator zonder user verification | Registreren of inloggen | Geweigerd |
| 5 | Ingelogd binnen 10 minuten | In Profiel een passkey of wachtwoord met TOTP toevoegen | Toegevoegd; logregel in het technische log |
| 6 | Een account met één methode | Die methode intrekken | Geweigerd met uitleg |
| 7 | Een account met twee methodes | Een methode intrekken | Ingetrokken; sessieversie opgehoogd; andere sessies eindigen |
| 8 | Een kijker | Profiel openen en een methode toevoegen | Toegestaan (in `KIJKER_TOEGESTAAN`) |

**Impact:** code (`passkey.js` zonder inline script, routes voor registratie en inloggen, Profiel), datamodel (passkeys per account, `gebruikte_challenge`), security.
**Testplan:** pytest op challenges en minimaal één methode; Playwright met de virtuele authenticator van Chromium, ook met user verification uit.
**Route:** log in als Kees met wachtwoord en TOTP, voeg in Profiel een passkey toe (Touch ID of telefoon), log uit, log in met de passkey, trek het wachtwoord in.

### M1-07 Worker en opschoning

**Label:** `taak` · **Aegis:** ja (databaserechten `planner_taken`)
**Story:** Als beheerder wil ik dat oude logregels en challenges vanzelf verdwijnen, zodat de bewaartermijn van 5 jaar zonder handwerk geldt.
**ADR's:** 006, 007 (`ADR-007-achtergrondtaken.md`), 009, 010

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Logregels van 5 jaar en 1 dag oud en van precies 5 jaar oud | Opschoning | De eerste weg, de tweede blijft |
| 2 | Een `gebruikte_challenge` van 6 minuten oud | Opschoning | Verwijderd |
| 3 | Na `OPSCHOON_TIJDSTIP`, taak vandaag nog niet gedraaid | Lus | Eén run met aantallen in `taakrun` en één logregel `opschoning.uitgevoerd` |
| 4 | Twee workers | Tegelijk | De advisory lock laat één run toe |
| 5 | De taak gooit een fout | Lus | Run mislukt met vaste omschrijving; de lus draait door; hartslag wordt bijgewerkt |
| 6 | Hartslag ouder dan 2 minuten | `flask taken gezond` | Ongezond |

**Impact:** code (`flask taken draai`, `flask taken gezond`), uitrol (healthcheck `worker`), security (`planner_taken` heeft niets op accounts). De stap voor de organisator en de taak `ideeen` komen in de milestone met activiteiten.
**Testplan:** pytest met een vaste klok op de grens van 5 jaar, de lock en de foutafhandeling.
**Route:** zet `OPSCHOON_TIJDSTIP` een minuut vooruit in `.env`, herstart `worker`, kijk na een minuut in `taakrun` en in het log.

### M1-08 Technisch log en statuspagina

**Label:** `feature` · **Aegis:** ja (beheerroutes)
**Story:** Als beheerder wil ik het technische log en de status van de planner zien, zodat ik zonder servertoegang weet wie wat deed en of alles draait.
**ADR's:** 006, 010, 015

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | 120 logregels | Bram opent het technische log | Nieuwste 50, bladeren per 50 |
| 2 | Bram | `GET /status` en `/status.json` | Versies, migratieversie, hartslag, laatste opschoning en `CONCEPTEN_INGESCHAKELD`; uit één functie |
| 3 | Hartslag ouder dan 2 minuten of mislukte opschoning | `/status` | Waarschuwing |
| 4 | Een herkenbaar nepgeheim in de omgeving | `/status`, `/status.json` en `taakrun` | Het geheim staat nergens |
| 5 | Wies (bewerker) of Kees (kijker) | Log of status | 403 |

**Impact:** code (twee schermen, één statusfunctie). Onderdelen voor de site, concepten, kalenderbronnen en tokens uit ADR-010 komen met hun eigen milestone. Het planningslog komt met de activiteiten.
**Testplan:** pytest op paginering, waarschuwingen en het nepgeheim; de rechtentest uit M1-04 dekt 403.
**Route:** log in als Bram, open het log na M1-05, stop de worker drie minuten en zie de waarschuwing op `/status`.

### M1-09 Uitrol achter de gedeelde Traefik

**Label:** `taak` · **Aegis:** ja (koppen, rem op inloggen)
**Story:** Als beheerder wil ik de planner op `planner.dajaks.nl` installeren volgens de beheerdocumentatie, zodat de vereniging hem kan gaan gebruiken.
**ADR's:** 009, 010, 013, 001

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | De labels op `web` | Proeven in `tests/proxy/` tegen de dev-Traefik | TLS-, kop-, rem-, health- en padproeven uit ADR-013 die `web` raken slagen |
| 2 | 25 POST's op `/inloggen` in een minuut | Vanaf één IP | Vanaf de 21e 429; GET nooit |
| 3 | Een verzoek naar `/uitnodiging/<code>` | Toegangslog | Code gemaskeerd, geen querystring |
| 4 | Akkoord van de stakeholder | Installatie volgens `documentatie/beheer/installatie.md` | Planner bereikbaar, eerste beheerder via de CLI, proeven slagen op de server |

**Impact:** uitrol (labels, netwerken `dajaks_planner_voorkant` en `achterkant`, Gunicorn-logklasse), documentatie (installeren, bijwerken, back-ups volgens de regeling van botenloodsbeheer).
**Testplan:** `tests/proxy/` met één commando; na de uitrol dezelfde proeven op de server.
**Route:** volg `documentatie/beheer/installatie.md` stap voor stap op een schone map; voer daarna de `curl`- en `openssl`-proeven uit de beheerdocumentatie uit.

## 3. Afhankelijkheden en parallel werk

| Story | Hangt af van | Kan parallel met |
|-------|--------------|------------------|
| M1-01 | geen | geen |
| M1-02 | M1-01 | geen |
| M1-03 | M1-02 | M1-07 |
| M1-04 | M1-03 | M1-07 |
| M1-05 | M1-04 | M1-06, M1-07 |
| M1-06 | M1-04 | M1-05, M1-07 |
| M1-07 | M1-02 | M1-03 tot en met M1-06 |
| M1-08 | M1-04, M1-07 | M1-05, M1-06 |
| M1-09 | alle andere | geen (latere milestone) |

M1-05 en M1-06 raken allebei `gebruiker`, de sessieversie en de migraties. Bouwen ze tegelijk, dan legt de regie vooraf de kolommen en de volgorde van de migraties vast. Elk agent krijgt een eigen testdatabase.

## 4. Buiten de milestone

| Onderdeel | Reden |
|-----------|-------|
| Container `api`, robottokens, `/tokens`, het entrypoint `intern` en het netwerk `koppeling` (ADR-005, ADR-013) | Nog geen integratiecontainer die de API aanroept |
| Integratiecontainers (ADR-012, ADR-017) | Vallen volgens de opdracht buiten de basis |
| Activiteiten, planregels, kalender, dashboard, waarschuwingsscript (ADR-002, ADR-016) | Volgende milestone |
| Taak `ideeen` en de opschoonstap voor de organisator (ADR-006, ADR-007) | Hebben de tabel `activiteit` nodig |
| Planningslog en het filter **Vaste gegevens door bewerkers** | Er zijn nog geen planningswijzigingen |
| Onderdelen van de statuspagina voor site, concepten, bronnen en tokens | Komen met de functie die ze meet |
| M1-09 uitrol achter Traefik | Besluit van de stakeholder 2026-12-23: latere milestone; blijft een los issue |
| Mail, ongedaan maken, CSV | Besluiten van de stakeholder: niet in v1 |

**Wel in de basis door een ADR:** de worker met de opschoning (ADR-006 eist het opschonen van logregels en `gebruikte_challenge`, ADR-010 de hartslag) en `taakrun`.

## 5. Open vragen

Alle vragen zijn op 2026-12-23 beslist. 1, 2 en 9: besluit van de stakeholder. 3 tot en met 8: voorstel van apex overgenomen door de regie; 4 tot en met 7 staan nu in ADR-001 en ADR-006.

| # | Vraag | Besluit | Aan | Status |
|---|-------|-----------------------------------------|-----|------------|
| 1 | Alle ADR's staan op Voorstel. Mag de bouw erop steunen? | Vastgesteld | stakeholder | beslist |
| 2 | Uitrol op de server (M1-09) vraagt akkoord; valt die binnen de milestone? | Nee, M1-09 gaat naar een latere milestone | stakeholder | beslist |
| 3 | Komen `planner_api` en `DB_API_WACHTWOORD` al in M1? | Nee; alleen `planner_web` en `planner_taken`, plus de eigenaar voor `migrate` | foundation | beslist |
| 4 | Uitloggen staat in geen ADR. Eindigt uitloggen alleen deze sessie of alle? | Alleen het cookie wissen; wie een gestolen sessie vermoedt, laat een beheerder herstellen | foundation, aegis | beslist |
| 5 | Krijgt een geslaagde of mislukte inlog een logregel? ADR-006 noemt "accounts en inlogmethodes", niet inloggen zelf | Alleen de blokkade na vijf pogingen en een geslaagde inlog loggen; geen regel per mislukte poging | foundation | beslist |
| 6 | Een tweede uitnodiging voor hetzelfde account: blijft de eerste link geldig? | Nee, de nieuwe link vervangt de oude hash | foundation | beslist |
| 7 | Verwijderen: hard verwijderen of blokkeren met vlag? | Hard verwijderen; de naam blijft via `actor_naam` in het log (ADR-006) | foundation | beslist |
| 8 | Seeddata voor `ontwikkeling` en `test`? | Een seed met drie verzonnen accounts, één per rol, alleen buiten productie (ADR-009) | foundation | beslist |
| 9 | Draaien ruff en pytest in GitHub Actions? | Ja, op elke pull request, zonder geheimen (in M1-01) | stakeholder | beslist |

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v0.1.0 | 2026-12-23 | Eerste voorstel |
| v0.2.0 | 2026-12-23 | Besluiten stakeholder verwerkt: ADR's vastgesteld, M1-09 buiten de milestone, CI in M1-01, open vragen beslist |
| v0.3.0 | 2026-12-23 | M1-05: bevestiging na nieuwe inlog, logcode `gebruiker.gedeblokkeerd`, CLI `herstellen` |
| v0.4.0 | 2026-12-24 | Definition of done bijgewerkt na de merge van M1-05, M1-06 en M1-08; bijwerken en back-ups naar M1-09 |
| v0.4.1 | 2026-12-24 | Release 0.1.0 na akkoord van de stakeholder |
