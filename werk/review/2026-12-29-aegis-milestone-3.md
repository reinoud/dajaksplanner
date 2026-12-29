# Statische securityanalyse milestone 3

**Datum:** 2026-12-29
**Door:** aegis
**Scope:** de hele codebase op `main` (commit d37e23b), met nadruk op milestone 3 (`git log v0.3.0..main`, 33 commits): robottokens, `app/api/`, de integratiecontainers, migraties `0012` tot en met `0017`, de planfuncties, `docker-compose.yml`, `compose.dev.yml`, `.github/` en `docker/`. Getoetst tegen ADR-005, 007, 009, 010, 011, 012, 013, 015, 016 en 017 en overlay §5, §6 en §8. Vergeleken met `.github/` en `docker/` van botenloodsbeheer.
**Soort:** statische analyse met reproducties in de eigen testdatabase `planner_aegis_m3_test`. Geen pentest en geen live test tegen de server.

## Oordeel

Goed genoeg voor milestone 3. Binnen de beoordeelde scope heb ik geen bevinding met ernst hoog of middel gevonden. De controle per aanroep volgt ADR-005 in de juiste volgorde, de databaserechten van `planner_api` zijn per kolom beperkt, en de import verwijdert niets en raakt geen rij met herkomst `hand`. Er zijn drie nieuwe bevindingen met ernst laag.

| ID | Ernst | Bevinding | Issue |
|----|-------|-----------|-------|
| AEG-M3-01 | laag | Een niet-intern netwerk `voorkant` of `koppeling` valt na de installatie niet meer op | #145 |
| AEG-M3-02 | laag | De integratiecontainer logt een 401, 403 of 422 van de planner als gewone regel "Doorgegeven" | #146 |
| AEG-M3-03 | laag | Een uitgebracht image wordt na de release niet meer gescand | #147 |

## Bevindingen

### AEG-M3-01 Niet-interne netwerken vallen niet op (laag)

**Waar.** `docker-compose.yml`, de netwerken `voorkant` en `koppeling` (`external: true`); `documentatie/beheer/installatie.md` stap 1 en "Integratiecontainers op de server"; `documentatie/beheer/bijwerken.md`.

**Wat.** Compose neemt een extern netwerk over zoals het bestaat en toetst `internal` niet. De controle met `docker network inspect` staat alleen in de installatie. Op de server bleken beide netwerken niet intern (#98), omdat de server zijn netwerken centraal aanmaakt in een eigen compose-bestand; daar ontbrak `internal: true`. Niemand zag dat tot de uitrol van M3-11. Zonder `internal` hebben `web` en `api` een weg naar buiten, en heeft de host een adres in `KOPPELNET`, de standaardwhitelist van elk robottoken.

Daarnaast zeggen het commentaar in `docker-compose.yml` ("alleen opendata.rijksoverheid.nl op `buiten`") en `integratiecontainers.md` regel 15 ("bereikt … alleen zijn eigen bron") meer dan het netwerk doet. `buiten` is een gewoon bridgenetwerk: de grens zit in de code (`BRON_URL`), niet in het netwerk.

**Reproductie.** Het incident van 2026-12-29 in #98. In `bijwerken.md` staat geen netwerkcontrole (gezocht op `internal` en `network`).

**Voorstel.** Eén controle in `bijwerken.md` die bij elke update draait en stopt bij een afwijking, bijvoorbeeld `docker network inspect … --format '{{.Name}} {{.Internal}}'` met als verwachting twee keer `true`, en dezelfde regel in het sjabloon van het draaiboek. De tekst over `buiten` aanpassen: de container roept alleen `BRON_URL` aan, het netwerk laat meer toe. Een egress-proxy past niet bij de omvang.

### AEG-M3-02 Een weigering staat als "Doorgegeven" in het log (laag)

**Waar.** `integratie/__main__.py`, `lees_en_stuur`, de regel `logger.info("Doorgegeven aan de planner: %s, status %s", pad, status)`.

**Wat.** Elke status van de API krijgt dezelfde INFO-regel. Een ingetrokken, verlopen of verkeerd token (401, 403) of een afgewezen invoer (422) leest als een geslaagde overdracht. De planner zelf logt `api.geweigerd` in het technisch log, en `/status` waarschuwt pas na 3 dagen (vakanties) of 8 dagen (evenementen). Bij de uitrol van vandaag moest de beheerder het technisch log openen om te zien dat 401 een ingetrokken token was.

**Reproductie.** `test_integratie_401.py`: met een nep-`roep_api` geven 200, 401, 403 en 422 alle vier precies één INFO-regel die begint met "Doorgegeven aan de planner". Positieve controle: 200 geeft dezelfde regel, zoals bedoeld.

**Voorstel.** Alleen 2xx logt "Doorgegeven". 401 en 403 loggen op WARNING "Geweigerd door de planner (status …): controleer het token op /tokens", 422 op WARNING "Afgewezen door de planner". Geen tokenwaarde en geen antwoordtekst in de regel.

### AEG-M3-03 Uitgebrachte images worden niet opnieuw gescand (laag)

**Waar.** `.github/workflows/images.yml` (Trivy alleen bij `release: published`) en `.github/workflows/audit.yml` (wekelijks alleen `uv audit` op `uv.lock`).

**Wat.** Trivy scant een image één keer, vóór de push. Een kwetsbaarheid in Debian of in Python die daarna bekend wordt, blijft in het draaiende image tot de volgende release. `uv audit` ziet alleen de Python-pakketten uit `uv.lock`, niet `libpq5`, OpenSSL of het basisimage. Dependabot stelt na 14 dagen een nieuwe digest voor, maar dat leidt alleen tot een pull request en niet tot een release. Dit geldt voor beide images, ook het integratie-image op het netwerk `buiten`. Botenloodsbeheer heeft dezelfde lacune.

**Reproductie.** Niet nodig: beide triggers staan in de workflows.

**Voorstel.** Een tweede job in `audit.yml` die wekelijks de laatste release van beide images uit ghcr.io scant met het image uit `docker/Dockerfile.trivy`, met `--ignore-unfixed --severity CRITICAL,HIGH --ignorefile .trivyignore`. Een mislukte geplande run meldt GitHub al aan de beheerder. `SECURITY.md` noemt de scan erbij.

## Wat ik heb gecontroleerd zonder bevinding

### Databaserechten op migratie 0017

Uitgevoerd met `test_rechten_m3.py` op `upgrade head` (uitkomst `HEAD 0017`), met `has_table_privilege` en `has_column_privilege` per rol, tabel, kolom en recht over `pg_class` in `public`.

| Rol | Tabel | Rechten |
|-----|-------|---------|
| planner_api | robottoken | SELECT; UPDATE op laatst_gebruikt_op |
| planner_api | logregel | INSERT; SELECT op id, tijdstip |
| planner_api | vakantie, evenement | SELECT en INSERT op naam, van, tot, herkomst, bron_sleutel; UPDATE op naam, van, tot |
| planner_api | taakrun | INSERT op taak, status, gestart_op, beeindigd_op, aantallen, foutmelding; SELECT op id |
| planner_api | alembic_version | SELECT |
| planner_web | robottoken | SELECT, INSERT; UPDATE op ingetrokken_op (#105) |
| planner_taken | activiteit | SELECT, INSERT; UPDATE op datum, einddatum, niet_dit_jaar_door, niet_dit_jaar_reden |
| overige | | ongewijzigd ten opzichte van het rapport van M2 |

Alle drie de rollen zijn geen superuser, mogen geen rollen of databases maken, hebben geen BYPASSRLS, geen CREATE op `public`, geen lidmaatschap van een andere rol en geen rechten op reeksen; `pg_default_acl` is leeg. `planner_api` en `planner_taken` hebben niets op `gebruiker`; `planner_taken` niets op `robottoken`.

15 verboden handelingen geven `permission denied`, onder meer `planner_api` die `herkomst` zet, een vakantie verwijdert, een token maakt of intrekt, rechten wijzigt, `logregel.gegevens` of `gebruiker` leest of `evenement.zeker` wijzigt, en `planner_web` die `verloopt_op` of `whitelist` van een token wijzigt of een token verwijdert. 4 toegestane handelingen slagen als positieve controle. Dat `planner_web` een intrekking kan terugdraaien, is restrisico #105; ik zie er niets nieuws aan.

### Tokens en API

- **Controle per aanroep.** `tokens.controleer` volgt ADR-005: vaste lengte en voorvoegsel, opzoeken op prefix (uniek), `hmac.compare_digest` op de hash, dan ingetrokken, verlopen, IP en recht. Onbekend, ingetrokken, verlopen en IP geven dezelfde 401; alleen een ontbrekend recht geeft 403. `tests/test_api.py` dekt elke reden.
- **Proxykop en grootte.** `API_PROXY_GEHEIM` is verplicht met minstens 32 tekens, dus een lege kop matcht nooit. De vergelijking is tijdconstant. `lees_body` vangt een body zonder Content-Length (#127 is het restje).
- **Clientadres.** `ProxyFix` met `PROXY_HOPS`. Een verkeerde waarde faalt dicht: het adres wordt dat van Traefik op `voorkant`, buiten `KOPPELNET`. De router gebruikt `ClientIP`, dat geen kop leest.
- **Import.** JSON met een te diepe nesting of een getal van meer dan 4300 cijfers geeft 422. Namen zijn begrensd en printbaar, datums strikt `JJJJ-MM-DD`, `bron_id` een echte int tot 2^63 − 1. Het `WHERE herkomst = 'import'` in de update laat een bewerker winnen. Het datumvenster is #118.
- **Integratiecontainers.** Uid 10001, alleen-lezen, `cap_drop: ALL`, geen omleidingen, een harde tijdgrens met SIGALRM, 20 MB, geen proxy uit de omgeving, TLS-controle van urllib aan. Een fout logt alleen het type.

### Rollen, invoer en sjablonen

De nieuwe endpoints (`andere_datum`, `verzet`, `dit_jaar_niet`, `toch_plannen`, `waarschuwingen`, `mogelijkheden`) staan in `app/rollen.py` zoals ADR-015 vraagt; `/tokens` staat in geen lijst en is dus alleen voor de beheerder, met recente inlog bij intrekken. `waarschuwingen_bij` begrenst `id` op `MAX_ID`. `waarschuwing.js` zet alleen HTML van de eigen server in de pagina; Jinja codeert namen van Uit Dordrecht. Geen `|safe` of `Markup` in `app/`.

### Vergelijking met botenloodsbeheer

In `.github/` en `docker/` ontbreekt niets wat botenloodsbeheer wel heeft. De Dependabot-ingang voor `pip` in `/integratie` is niet nodig, want het integratie-image gebruikt alleen de standaardbibliotheek. De planner heeft meer: `test.yml`, `audit.yml` en de controle op waivers met einddatum. Meldknop, secret scanning en push protection staan aan; `main` is beschermd met de check `test`, ook voor beheerders. Dependabot-alerts staan in beide repositories uit; de wekelijkse `uv audit` (#59) vangt dat voor Python op.

## Open vraag

In het technisch log van de uitrol is `integratie-rijksoverheid` (token 1) om 15:45 ingetrokken. De stakeholder noemde het teruggezette bestand `goed` "gelijk aan integratie-rijksoverheid", en dat bestand gaf om 15:54 status 200. Statisch houdt de intrekking stand (code en test), dus waarschijnlijk staat in `goed` een later gemaakt token. Ga dat na op `/status`: daar hoort een niet-ingetrokken token met "laatst gebruikt" rond 15:54 te staan. Ontbreekt dat, dan werkt een ingetrokken token nog en is het een bevinding met ernst hoog.
