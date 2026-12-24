# Statische securityanalyse milestone 1

**Datum:** 2026-12-24
**Door:** aegis
**Scope:** de hele codebase op `main` (commit 7f7932d): M1-01 tot en met M1-08. Getoetst tegen ADR-001, 006, 007, 009, 010, 013 en 015 en `docs/PROJECT-OVERLAY.md` §5, §6 en §8.
**Soort:** statische analyse met reproducties in een eigen testdatabase. Geen pentest en geen live test.

## Oordeel

Goed genoeg voor milestone 1. Binnen de beoordeelde scope heb ik geen bevinding met ernst hoog gevonden. De authenticatie, de sessies, CSRF, standaard geweigerd en de databaserechten sluiten over alle stories heen op elkaar aan. Er zijn twee bevindingen: één middel en één laag. Beide raken de uitrol en het onderhoud, niet de code van de stories.

| ID | Ernst | Bevinding | Issue |
|----|-------|-----------|-------|
| AEG-M1-01 | middel | Geen bijwerkmechanisme en geen kwetsbaarheidscontrole voor vastgepinde afhankelijkheden en images | #27 |
| AEG-M1-02 | laag | `migrate` draait als superuser, terwijl ADR-009 een eigenaar noemt | #28 |

## Bevindingen

### AEG-M1-01 Geen bijwerkmechanisme voor vastgepinde versies (middel)

**Waar.** `docker/Dockerfile:1-20`, `compose.dev.yml:25,116`, `.github/workflows/test.yml:33`, `pyproject.toml:35`. Er is geen `.github/dependabot.yml`.

**Wat.** Alles is vastgepind: pakketten in `uv.lock` met `exclude-newer` op 2026-12-09, de images van Python, uv, PostgreSQL en Traefik op een digest, en de actions op een commit-SHA. Dat is goed voor reproduceerbaarheid. Maar niets houdt die versies bij, en niets in CI meldt een bekende kwetsbaarheid. `docker/Dockerfile:1` noemt een bijwerktool die niet is ingericht. Botenloodsbeheer heeft beide wel: een `dependabot.yml` en een Trivy-scan in de imageworkflow.

**Reproductie.** `uv audit --frozen` op 2026-12-24: geen bekende kwetsbaarheden in 42 pakketten. De stand is nu dus schoon. Het probleem zit in de maanden na de uitrol.

**Voorstel.** Neem `dependabot.yml` van botenloodsbeheer over (uv, github-actions, docker, docker-compose, cooldown 14 dagen). Zet `uv audit --frozen` als stap in de testworkflow. Leg vast wanneer de regie `exclude-newer` ophoogt. Een imagescan kan bij M1-09 of bij de eerste release.

### AEG-M1-02 `migrate` als superuser (laag)

**Waar.** `compose.dev.yml:30,57`; ADR-009 regel 18 en 19; `documentatie/beheer/installatie.md:16`.

**Wat.** `migrate` gebruikt `planner`, de `POSTGRES_USER` van het PostgreSQL-image, en dat image maakt die rol als superuser. De ADR en de documentatie noemen `planner` de eigenaar. Het wachtwoord staat alleen in de omgeving van `db` en `migrate`, niet in die van `web` of `worker`. Het risico is daarom beperkt.

**Voorstel.** Kies bij M1-09: in productie een aparte superuser voor `db-init.sh` en `planner` als eigenaar zonder superuser, of het huidige gebruik accepteren en ADR-009 en de documentatie aanpassen.

## Wat ik heb gecontroleerd zonder bevinding

### Databaserechten over alle migraties samen

Uitgevoerd met `test_rechten_m1.py` in de scratchpad, op `planner_aegis_m1_test` na `upgrade head`. Bron: `information_schema.role_table_grants`, `information_schema.column_privileges`, `pg_roles`, `pg_tables` en `pg_default_acl`.

| Rol | Tabel | Rechten |
|-----|-------|---------|
| planner_web | alembic_version | SELECT |
| planner_web | gebruiker | SELECT, INSERT, UPDATE, DELETE |
| planner_web | gebruikte_challenge | SELECT, INSERT |
| planner_web | logregel | SELECT, INSERT |
| planner_web | passkey | SELECT, INSERT, DELETE; UPDATE alleen op `teller` en `laatst_gebruikt_op` |
| planner_web | taakrun | SELECT |
| planner_web | uitnodiging | SELECT, INSERT, UPDATE, DELETE |
| planner_taken | gebruikte_challenge | SELECT, DELETE |
| planner_taken | logregel | SELECT, INSERT, DELETE |
| planner_taken | taakrun | SELECT, INSERT, DELETE; UPDATE alleen op `status`, `beeindigd_op`, `aantallen`, `foutmelding`, `bijgewerkt_op` |

Alle tabellen zijn van `planner`. Geen van beide rollen is superuser of mag rollen of databases maken. Ze hebben geen CREATE op het schema, geen rechten op de reeksen en geen standaardrechten. `planner_taken` heeft niets op `gebruiker`, `passkey` en `uitnodiging`. Dat klopt met ADR-006 en ADR-007.

De tweede test bewijst het in beide richtingen. Zeventien verboden handelingen geven een rechtenfout, zoals `planner_web` die het log wijzigt of een publieke sleutel van een passkey overschrijft, en `planner_taken` die accounts leest. Vijf toegestane handelingen slagen als positieve controle.

Wat overblijft is de standaard van PostgreSQL voor PUBLIC: TEMP op de database en CONNECT op `postgres`. Dat geeft geen toegang tot gegevens en vraagt geen actie.

### Routes, sessies en CSRF

Uitgevoerd met `test_routes_m1.py` in de scratchpad, over de hele `url_map`:

- Zonder inlog leiden alle 20 combinaties van route en methode buiten de open lijst naar `/inloggen`.
- Alle 19 POST-routes weigeren een verzoek zonder CSRF-token met 400 en de melding van `formulier_verlopen`. Ingelogd als beheerder met een recente inlog (positieve controle: `/gebruikers` geeft 200) komt er geen logregel bij en blijft de sessie geldig. Ook de open routes onder `/uitnodiging/` en de passkeyroutes zijn beschermd.
- Standaard geweigerd voor bewerker en kijker dekt `tests/test_rollen.py` al met een test over de `url_map` (#20).

Verder per onderwerp, op basis van de code:

- **Sessie.** De cookie bevat account-id, sessieversie en inlogtijdstip, nooit de rol (`app/inloggen.py:52-65`). Elk verzoek laadt het account en controleert actief en sessieversie. De 12 uur gelden absoluut, ook als Flask de cookie verlengt. Inloggen wist eerst de oude sessie, dus geen sessiefixatie. `Secure` volgt uit `BASIS_URL`, die in productie https moet zijn.
- **Recente inlog.** Elke beheer- en profielhandeling controleert de 10 minuten. `hervat` controleert ze opnieuw bij de POST. Een onthouden handeling gaat alleen mee naar hetzelfde account. Het doel na de inlog komt uit de ondertekende sessie, nooit uit het verzoek, dus er is geen open redirect.
- **Beheerhandelingen.** `_vergrendel` controleert onder een slot of de actor nog een actieve beheerder is. Een rolwijziging tussen het laden van de pagina en de handeling heeft dus geen gevolgen.
- **Passkeys.** De challenge is gebonden aan soort en account, geldt 5 minuten en één keer, met `gebruikte_challenge` als bewijs. User verification is verplicht bij registreren en inloggen. Origin en RP-ID komen uit de configuratie.
- **Wachtwoord en TOTP.** argon2id, een dummyhash bij een onbekende naam en één melding voor elke mislukking. Een TOTP-stap telt één keer. Na vijf fouten is de wachtwoordinlog 15 minuten dicht, en de lock op de accountrij voorkomt een race op de teller.
- **Uitvoer.** Jinja escapet alles. Er is geen `|safe`, geen inline script en geen inline style. `tojson` in `log.html` is veilig in HTML-tekst.
- **Foutpagina's en logs.** Er staat geen debugmodus aan. SQL-parameters zijn verborgen (`hide_parameters`). Een configuratiefout noemt de variabele en nooit de waarde. Een taakfout logt alleen de klasse van de fout. Het log vervangt verboden velden op elk niveau.
- **Geheimen.** `.env.example` heeft lege waarden. De geschiedenis van git bevat geen sleutels, wachtwoorden, e-mailadressen, IP-adressen of serverpaden. De testsleutels in `tests/conftest.py` zijn als test herkenbaar.
- **Image en compose.** Het image draait als uid 10001, zonder pip. Compose zet `read_only`, `cap_drop: ALL` en `no-new-privileges`. `web` publiceert geen poort, en de database luistert lokaal alleen op 127.0.0.1. `.dockerignore` houdt `.env`, `secrets`, `docs` en `werk` buiten het image. De CI-workflow heeft alleen leesrechten en draait op `pull_request`.
- **Headers.** De applicatie zet alleen `Cache-Control: no-store` op alles behalve statische bestanden. CSP, HSTS, Referrer-Policy en de overige koppen komen van Traefik (ADR-013, M1-09).

## Restpunten zonder issue

Deze punten zijn besluiten in een ADR of hangen af van M1-09. Ze krijgen geen eigen issue.

- **Uitloggen beëindigt de sessie niet op de server.** Een bewaarde kopie van de cookie werkt na uitloggen nog tot 12 uur na de inlog (reproductie: 200 na uitloggen). ADR-001 accepteert dit; bij een vermoeden van diefstal herstelt een beheerder het account.
- **Het TOTP-geheim staat in de HTML van de uitnodigingspagina.** Een linkscanner van een mailprovider die de link opent, ziet het geheim. Die scanner kent het wachtwoord niet, en een passkey is niet te phishen. Het risico is klein; wie het wil verkleinen, toont de QR-code pas na een klik.
- **Blokkade van de wachtwoordinlog.** Wie een accountnaam kent, kan de wachtwoordinlog van dat account steeds 15 minuten dichtzetten. ADR-001 accepteert dit, omdat een passkey blijft werken en de CLI een uitweg geeft.
- **Afhankelijk van M1-09 (#11).** De rem op `/inloggen` en `/uitnodiging` (dekt ook de passkeyroutes en de groei van `gebruikte_challenge`), de grens van 1 MB op het verzoek (de applicatie zet zelf geen `MAX_CONTENT_LENGTH`), het maskeren van de code in het toegangslog, en de koppen. Zonder die rem kost elke inlogpoging een argon2-hash op een van de twee Gunicorn-workers.

## Niet getoetst

- De images zijn niet gescand op kwetsbaarheden in Debian-pakketten. Er is lokaal geen scanner, en installeren viel buiten de opdracht.
- Traefik-labels, TLS en de productieopbouw (M1-09).
- Geen live test tegen de dev-stack en geen browsertest. De e2e-tests heb ik niet gedraaid.
- `uv audit` raadpleegt OSV. Een kwetsbaarheid die daar nog niet staat, ziet het niet.
