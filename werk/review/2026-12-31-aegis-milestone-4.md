# Statische securityanalyse milestone 4

**Datum:** 2026-12-31
**Door:** aegis
**Scope:** alles wat na de analyse van M3 (commit d37e23b) op `main` kwam, tot en met d24da3f (34 commits, M4-01 tot en met M4-08). Nadruk op `integratie/`, `app/api/site.py`, migraties `0018` tot en met `0021`, `app/domein/status.py`, de pagina Klaar voor de site, beide compose-bestanden, `docker/` en `.github/`. Getoetst tegen ADR-012 (leidend), ADR-005, 009, 010, 013 en 015 en overlay §5, §6 en §8. Vergeleken met `.github/` en `docker/` van botenloodsbeheer.
**Soort:** statische analyse met reproducties (in de scratchpad van aegis, map `aegis-m4-09/`) in de eigen testdatabase `planner_aegis_m4_test` en één alleen-lezende controle in de testopstelling. Geen pentest en niets op dajaks.nl of de server.

## Oordeel

Goed genoeg voor M4-11 (alleen lezen op dajaks.nl). Binnen de beoordeelde scope heb ik geen bevinding met ernst hoog of middel gevonden. Het lezen van de site gebeurt zonder inlog en de API controleert elke waarde van buiten. De databaserechten volgen ADR-012 per kolom. De container kent precies één schrijfaanroep naar WordPress. Twee bevindingen met ernst laag raken de concepten en horen vóór M4-12 (proefconcept en knop) besloten te zijn.

| ID | Ernst | Bevinding | Issue |
|----|-------|-----------|-------|
| AEG-M4-01 | laag | Stap 1 (zoeken op slug) is op dajaks.nl niet getoetst, en er is geen grens op herhaald aanmaken | #206 |
| AEG-M4-02 | laag | Een shortcode in de beschrijving gaat uitvoerbaar naar WordPress | #207 |

## Bevindingen

### AEG-M4-01 Stap 1 niet getoetst op dajaks.nl, geen grens op herhaald aanmaken (laag)

**Waar.** `integratie/concepten.py`, `verwerk` en `_zoek`; ADR-012, Proeven en Gevolgen; criteria van M4-12 (#170).

**Wat.** "Geen dubbel concept" (overlay §5) steunt op stap 1: wie een concept met slug `planner-<kenmerk>` vindt, maakt geen nieuw. ADR-012 zegt twee keer dat het proefconcept dit gedrag op dajaks.nl toetst. De criteria van M4-12 vragen alleen "één concept, `wp_id` bewaard". In die gewone ronde vindt stap 1 niets, dus het terugvinden wordt op dajaks.nl nooit uitgeprobeerd.

Dat telt, omdat er geen grens is op het aantal pogingen. Een time-out, 408, 429 of 5xx bij stap 2 laat de opdracht open (besluit F3), en elke minuut volgt een nieuwe ronde. Geeft stap 1 op de site 200 met een lege lijst terwijl het concept er staat, dan ontstaat er elke minuut een concept. Dat gebeurt bijvoorbeeld als een plugin `status=any` of `context=edit` tegenhoudt. Een 401 of 403 bij stap 1 is wel veilig: dan meldt de container niets en maakt hij niets.

Een tweede gevolg van dezelfde lus: een opdracht die steeds een 5xx krijgt zonder dat er iets ontstaat, houdt de wachtrij tegen. De beheerder kan een open opdracht niet sluiten. `/status` waarschuwt na 10 minuten.

**Reproductie.** `test_aegis_m4_herhaling.py` met de nep-WordPress van `tests/test_integratie_concepten.py`. Met `Site(zoek=(200, b"[]"), maak=(500, b""))` geven vijf rondes vijf `POST`'s en geen resultaat aan de planner. Positieve controle: met het gewone zoeken en een 500 bij de eerste `POST` blijft het na vijf rondes bij één `POST`.

**Voorstel.** In M4-12 een stap die stap 1 op dajaks.nl toetst: na het proefconcept één keer zoeken op het kenmerk van de proef, met een eenmalige container die alleen `GET` doet. Verwacht: `gelukt` met hetzelfde `wp_id` en geen tweede concept. Daarnaast een besluit van de stakeholder, omdat het F3 raakt: na bijvoorbeeld drie rondes zonder uitkomst meldt de container `onzeker`. Dat kost een teller per kenmerk in het geheugen van de container. Het houdt een fout op de site bij hooguit drie concepten en maakt de wachtrij weer vrij.

### AEG-M4-02 Shortcode in de beschrijving gaat uitvoerbaar naar WordPress (laag)

**Waar.** `integratie/concepten.py`, `_body`; de invoer komt uit `_tekst` in `app/domein/vaste_activiteiten.py` via het formulier van een activiteit.

**Wat.** `_body` codeert `<`, `>` en `&`, zodat HTML en blokken van de editor als tekst aankomen. Een `[` blijft staan. Een bewerker kan zo een shortcode in de beschrijving zetten, en WordPress voert die uit: bij het voorbeeld door een redacteur en na publicatie voor elke bezoeker. Een bewerker heeft geen account in WordPress. Wat een shortcode kan, hangt af van de plugins op dajaks.nl, en dat is niet bekend. De redacteur ziet de shortcode in de editor, dus de kans is klein.

**Reproductie.** `_body` met beschrijving `[verzonnen_code optie="x"]` geeft die tekst letterlijk in `description`. In de testopstelling (WordPress 6.9.4) gaf `apply_filters("the_content", ...)` via `php -r` de uitgevoerde `[caption]`, terwijl `&#91;caption]` gewone tekst bleef. Er is geen concept gemaakt. The Events Calendar toont de beschrijving via `the_content`.

**Voorstel.** In `_body` na `html.escape` ook `[` vervangen door `&#91;`, voor titel en beschrijving. Het lezen decodeert al met `html.unescape`, dus de tekst komt gelijk terug. Eén test en een mutant.

## Info-punten (geen issue)

**Info 1, retry op `GET /site/leesverzoek`.** Getoetst met `docker compose config --format json` en een verzonnen env-bestand, voor beide compose-bestanden met het profiel `integratie`. Geen enkel label noemt `retry`. De router `api` heeft alleen `api-kop`, `api-iprem`, `api-tokenrem`, `api-3mb` en `proxykop`, en de buffering-middleware heeft geen `retryExpression`. De eigen Traefik in `compose.dev.yml` zet geen middleware op een entrypoint.

De instellingen van de gedeelde Traefik op de server zijn onbekend. Een middleware op het entrypoint `intern` geldt voor elke router daarop, ook die van botenloodsbeheer. Stap 3 van `documentatie/beheer/installatie.md` vraagt die controle niet; één regel "geen `http.middlewares` op `intern`" zou volstaan.

Los van Traefik kan de HTTP-client van Go een GET zelf één keer herhalen als de backend een hergebruikte verbinding sluit vóór het antwoord (zekerheid: onzeker, niet nagespeeld). Het gevolg blijft klein: één verloren leesverzoek, en de lezing volgt binnen `LEES_INTERVAL`.

**Info 2, onverwachte fout in de API.** `test_aegis_m4_info2.py`: een uitzondering in `GET /site/concepten` geeft 500 met `{"fout": "Internal Server Error"}` en een logregel met traceback en de tekst van de uitzondering. Een databasefout logt de SQL zonder waarden ("SQL parameters hidden", door `hide_parameters` in `app/config.py`). In `app/api/site.py` vond ik geen nieuw pad naar een 500: elke vorm, lengte, datum en elk id wordt vóór de database begrensd. Een eigen afhandelaar die alleen het type logt, zoals in de containers, mag, maar is niet nodig.

**Info 3, token van `integratie-wordpress`.** Stap 5 van `installatie.md` en het commentaar in beide compose-bestanden noemen alleen `--recht site:importeren`. ADR-012 (Grenzen) vraagt één token met ook `concepten:verwerken`. Zonder dat recht logt de container elke minuut een 403. Hoort bij M4-12.

**Info 4, beschrijving wordt tekst op de site.** Het formulier en de handleiding zeggen niet dat de beschrijving de omschrijving op dajaks.nl wordt. Migratie 0018 zette bij oude activiteiten een regel `Niveau: …` in de beschrijving, die zo mee naar het concept gaat. Een hint bij het veld voorkomt verrassingen.

**Info 5, twee containers tegelijk.** De API geeft open opdrachten zonder vergrendeling. Draaien er twee containers `integratie-wordpress` tegelijk, dan kunnen ze samen twee concepten maken; daarna meldt stap 1 `onzeker`. De documentatie vraagt nergens om een tweede container.

## Wat ik heb gecontroleerd zonder bevinding

### Databaserechten op migratie 0021

`test_aegis_m4_rechten.py` op `upgrade head` (uitkomst `HEAD 0021`), met `information_schema.role_table_grants` en `column_privileges`. 34 geslaagd: overzicht, 27 verboden en 6 toegestane handelingen.

| Rol | Tabel | Rechten |
|-----|-------|---------|
| planner_api | opdracht | SELECT; UPDATE op uitkomst, reden, wp_id, gepubliceerd, datum, einddatum, begin, eind |
| planner_api | activiteit | kolomrechten zoals ADR-012 Gevolgen; geen DELETE, commissie alleen bij INSERT, niets op concept_sinds |
| planner_api | keuze, leesverzoek | keuze SELECT, INSERT, DELETE; leesverzoek SELECT, DELETE |
| planner_web | opdracht | SELECT; INSERT zonder wp_id, uitkomst en gepubliceerd; UPDATE op uitkomst, reden, geopend_op |
| planner_web | keuze, leesverzoek | keuze SELECT; leesverzoek SELECT, INSERT |
| planner_taken | opdracht, keuze, leesverzoek | niets; op activiteit geen SELECT op organisator |

Verboden en geweigerd (`permission denied`), onder meer: `planner_api` maakt of verwijdert een opdracht, wijzigt `kenmerk` of `geopend_op`, leest `concept_sinds`; `planner_web` zet `wp_id` of `gepubliceerd`, verwijdert een opdracht of een leesverzoek, schrijft in `keuze`. Geen rol is superuser, mag rollen of databases maken, heeft BYPASSRLS of CREATE op `public`; `pg_default_acl` is leeg. Dat `planner_web` de hele tabel `activiteit` mag wijzigen, bestond al (0009).

### WordPress leidend (overlay §5)

De container kent één schrijfaanroep: `POST` naar `/wp-json/tribe/events/v1/events`, zonder `id` in de body, dus altijd een nieuw evenement. Elke andere aanroep naar de site is een `GET` met vaste parameters via `urlencode`. `tests/test_geen_schrijfaanroep.py` bewaakt dat statisch met een mutant per omweg (`_method`, `X-HTTP-Method-Override`, alias, `getattr`); `tests/test_integratie_concepten.py` kijkt naar wat WordPress ontvangt. Een heropende opdracht houdt haar kenmerk, zodat stap 1 eerst het bestaande concept zoekt. Binnen de code wijzigt of verwijdert de planner niets in WordPress.

### Container integratie-wordpress

- **Wachtwoord.** Alleen uit een bestand, elke ronde gelezen, één regel ASCII; `WP_GEBRUIKER` zonder dubbele punt. Elke fout logt alleen het type. Het lezen van de site stuurt geen `Authorization`.
- **Verkeer.** Geen omleidingen (de inlog gaat dus nergens anders heen), TLS-controle van urllib aan, 20 seconden met SIGALRM, 20 MB, geen proxy uit de omgeving. `BRON_URL` staat in `docker-compose.yml` vast op `https://dajaks.nl`.
- **Stap 1.** Een 401, 403, time-out of onleesbaar antwoord meldt niets en maakt niets. Meer dan één treffer of een andere slug geeft `onzeker`.

### API en web

- **`PUT /site/activiteiten`.** Vorm, lengte, afdrukbare tekens, datums 2000 tot en met 2100, `wp_id` tot 2^63−1, hooguit 2000 activiteiten en 1000 keuzes; één lezing tegelijk via een advisory lock; de veiligheidsgrens telt gepubliceerde opdrachten mee.
- **Concepten.** `GET /site/concepten` geeft alleen keuzes die in de lijst staan; het resultaat geeft 404 bij een id boven 2^31−1 en 422 bij een andere vorm. Een dubbel `wp_id` sluit als `onzeker` onder hetzelfde slot als de lezing. Alles wat de API stuurt, haalt de controle van de container: het webformulier laat in naam en beschrijving geen stuurteken behalve een regeleinde toe, dus de wachtrij loopt niet vast op een tab.
- **Rollen.** `concepten.*` en `planning.terugzetten` staan in geen lijst van `app/rollen.py`, dus alleen de beheerder. Kiezen en opnieuw openen geven 403 met de knop uit. Formulieren hebben een CSRF-token.
- **Weergave.** Geen `|safe` of `Markup` erbij; namen van de site gaan door de autoescape van Jinja. `keuzes.js` zet geen HTML in de pagina.
- **Status.** `/status` toont alleen aantallen en redenen uit vaste lijsten, nooit tekst van de site.

### Vergelijking met botenloodsbeheer

In `.github/` en `docker/` ontbreekt niets wat botenloodsbeheer wel heeft. Botenloodsbeheer heeft een Dependabot-ingang voor `pip` in `/integratie` (de planner gebruikt daar alleen de standaardbibliotheek) en voor voorbeeldbestanden die de planner niet heeft. De planner heeft meer: `test.yml`, de wekelijkse `uv audit` en sinds #147 een wekelijkse Trivy-scan van beide uitgebrachte images (actions op een SHA, alleen `contents: read`). `.dockerignore` houdt `.env`, `secrets/`, `OVERDRACHT.md` en `referentie/` buiten de build. Secret scanning en push protection staan aan; `main` is beschermd met de check `test`, ook voor beheerders, zonder force-push.

## Wat ik niet heb getoetst

- Het gedrag van dajaks.nl zelf: plugins, shortcodes, de REST-routes voor een Medewerker en caching. Daar gaat AEG-M4-01 over.
- De instellingen van de gedeelde Traefik op de server (Info 1).
- Concepten maken in de testopstelling: ik heb geen account, applicatiewachtwoord of concept aangemaakt.
- De volledige testsuite en de E2E-tests; alleen de drie reproducties hierboven draaiden.
- De eenmalige import (M4-05) en het dashboard heb ik alleen gelezen, zonder reproductie.
- De bekende punten #105, #181, #182, #190, #193 en #197. Geen van beide bevindingen maakt ze erger.
