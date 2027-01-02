# Dajaks jaarplanner

Webapplicatie waarmee de commissies van kanovereniging Dajaks hun activiteiten plannen en als concept klaarzetten op de website. De planner draait op `planner.dajaks.nl`, los van WordPress.

**Stand:** in ontwikkeling. De architectuur ligt vast in `docs/architecture/adr/`; de laatste release is `0.4.0` (2026-12-29). Release `0.2.0` draait sinds 2026-12-28 achter de gedeelde Traefik, met `docker-compose.yml`, de imagebouw met een scan (`.github/workflows/images.yml`) en de proxyproeven (`tests/proxy/draai.sh`). Wat er nu draait: een Flask-skelet met `db`, `migrate`, `web` en `worker` in `compose.dev.yml`, een startpagina in de Dajaks-huisstijl achter een inlog met passkey of met wachtwoord en TOTP, en de endpoints `/health/live` en `/health/ready`. De worker schoont dagelijks het log op en vult de feestdagen aan; de overige functies hieronder volgen per story. Lokaal starten staat in `documentatie/beheer/lokaal-starten.md`.

Deze README beschrijft verder wat de eerste versie gaat doen.

## Wat de applicatie doet

- **Kalender.** Een doorlopende kalender van 18 maanden met activiteiten, schoolvakanties (regio midden), feestdagen, lange weekenden en wekelijkse tochten, op elk scherm per maand als raster (ma tot en met zo) met een lijst van die maand eronder; wekelijkse tochten en lange weekenden staan alleen in het raster. Evenementen in Dordrecht staan niet in de kalender en geven alleen een waarschuwing (W1).
- **Vaste activiteiten als idee.** Terugkerende activiteiten komen elk jaar vanzelf als idee in de kalender, op een vaste plek in de maand, relatief aan een andere activiteit of aan het begin van de zomer- of wintertijd, als reeks of met een eigen datum.
- **Van idee naar de site.** Een activiteit gaat van idee (oranje) via klaar en concept (groen) naar op de site (blauw). Wie een idee niet wil, kiest een andere datum uit drie voorstellen of "dit jaar niet".
- **Cursussen en trainingen.** Een cursus is vier lessen op vier opvolgende zaterdagochtenden of woensdagavonden; de zwembadtraining vier opvolgende zaterdagen. In de planner is het één activiteit, op de site vier evenementen.
- **Planregels.** De datumregels (feestdagen, lange weekenden, vormen, overslaan) staan als zuivere laag in `app/planregels/`; `app/domein/ideeen.py` gebruikt ze voor de vaste activiteiten.
- **Vaste activiteiten.** Bewerkers en beheerders leggen terugkerende activiteiten vast onder `/vaste-activiteiten`: vorm, soort, aantal dagen, tijden en overslaan. De taak `ideeen` van de worker maakt er elke nacht de ontbrekende ideeën bij tot 18 maanden vooruit; opslaan rekent ze direct opnieuw uit, alleen vanaf vandaag en zonder ideeën die een bewerker met de hand wijzigde of die een status vanaf klaar hebben. Een vaste activiteit heeft ook standaardkeuzes voor WordPress (categorieën, tags, locatie en organisator, als `wp_id` uit de keuzelijsten van de site) die een nieuw idee overneemt; bij een cursus of training staat de categorie `opleidingen` voorgeselecteerd (`app/domein/keuzes.py`).
- **Kalender en activiteiten.** Iedereen met een account leest de kalender op `/kalender` en opent een activiteit. Bewerkers en beheerders voegen een eigen activiteit toe (status idee), wijzigen een idee, zetten het op klaar en terug, en verwijderen een eigen idee. Een cursus of training staat als vier lessen in de kalender; elke les opent dezelfde activiteit. Een bewerker wijzigt de keuzes voor WordPress van een idee; vanaf klaar zijn ze alleen te lezen. Een activiteit die klaar is, is alleen te lezen. Elke wijziging met de hand aan een idee van een vaste activiteit beschermt het tegen herrekenen. Een idee van een vaste activiteit kan niet weg. **Andere datum** toont bij een idee hooguit drie voorstellen binnen zes weken, zonder vakantie, lang weekend of waarschuwing, elk met een reden (`app/planregels/voorstellen.py`); een vinkje, standaard uit, schuift de ideeën mee die via `relatief` van dit idee afhangen (`app/domein/verzetten.py`, logactie `activiteit.meegeschoven`). **Dit jaar niet** haalt het idee van een vaste activiteit uit de kalender, met een reden; het blijft grijs in de lijst met mogelijkheden (`/mogelijkheden`, voor elke rol) met wie, wanneer en waarom. **Toch plannen** zet het terug op de oude datum als die vrij is, anders op het eerste voorstel (`app/domein/activiteiten.py`, logacties `activiteit.dit_jaar_niet` en `activiteit.toch_gepland`). De taak `ideeen` en het herrekenen laten zo'n idee staan; wie en reden gaan na 5 jaar weg (ADR-006).
- **Planningslog.** Bewerkers en beheerders lezen op `/planningslog` de planningsacties (nieuwste 50, bladeren per 50), met het filter **Vaste gegevens door bewerkers**. Onder een activiteit staat haar eigen log. De kijker ziet geen log. De logregel bewaart de rol van het account op het moment van schrijven (`logregel.actor_rol`).
- **Wekelijkse tochten.** Vaste tochten, zoals op zondagochtend of op dinsdagavond in de zomertijd, staan als achtergrondregel in de kalender.
- **Waarschuwingen.** De planner waarschuwt bij botsingen (W1 tot en met W8), zoals een open dag tijdens een vakantie of een activiteit in de week van Kerst. De waarschuwing staat als tekst met haar code bij het datumveld van de activiteit en in de kalender, voor een cursus of training per les. Een waarschuwing houdt niemand tegen. De regels staan zuiver in `app/planregels/waarschuwingen.py`; `app/domein/waarschuwingen.py` laadt de planning. Het kleine script `app/static/js/waarschuwing.js` toont ze al tijdens het invullen, zonder te verzenden: het vraagt na het wijzigen van soort, variant, datum, einddatum of tijd `GET /activiteiten/waarschuwingen` op (bewerker en beheerder) en zet het antwoord in het veld met `role="status"`. Zonder script verschijnen ze na het opslaan.
- **Dashboard.** De startpagina `/`, voor elke rol, alleen lezen: de ideeën van de komende 56 dagen, de activiteiten met een waarschuwing in de komende 6 maanden (code en tekst, bij een cursus of training per les) en het aantal activiteiten per status per maand over de 18 maanden van de kalender (`app/domein/dashboard.py`). Een idee met dit jaar niet en wekelijkse tochten staan er niet op. Een cursus of training met minstens één les op de site krijgt een blok met "2 van 4 lessen op de site" (M4-08). `/status` toont ook de laatste lezing van dajaks.nl en waarschuwt bij een opdracht die langer dan 10 minuten open staat, bij elke mislukte of onzekere opdracht en bij een activiteit die langer dan 30 dagen op concept staat.
- **Activiteiten van de site.** `PUT /api/v1/site/activiteiten` (recht `site:importeren`) neemt de gepubliceerde evenementen van dajaks.nl over: een bekend `wp_id` wordt bijgewerkt, een onbekend wordt een activiteit "van de site", een verdwenen activiteit krijgt `van_site_weg_op`, en een wekelijkse tocht (categorie clubtochten) staat niet in kalender, dashboard en waarschuwingen. Minder dan de helft van de bekende activiteiten geeft 409 (`veiligheidsgrens`). `GET /api/v1/site/leesverzoek` haalt een leesverzoek op. Het niveau is een getal van 0 tot en met 3. Categorieën, tags, locatie en organisator van een activiteit van de site worden bewaard als `wp_id`. De container `integratie-wordpress` leest de site en roept deze routes aan.
- **Eenmalige import.** Een beheerder importeert de bestaande planning één keer met `flask planning importeren <bestand>` (JSON), na de eerste geslaagde lezing van WordPress. Alleen records met status `idee` worden activiteiten (soort `overig`, lege commissie); categorie, tags, locatie en organisator worden op naam aan de keuzelijsten gekoppeld en een onbekende naam blijft leeg. Een tweede import of een import zonder lezing wordt geweigerd, een ongeldig record laat alles mislukken, en het log (`planning.geimporteerd`) bevat alleen aantallen (`app/domein/importeren.py`, `documentatie/beheer/importeren.md`).
- **Concepten in WordPress.** Een beheerder zet activiteiten als concept klaar in The Events Calendar op dajaks.nl. Publiceren gebeurt in WordPress; daarna is WordPress leidend. De container `integratie-wordpress` maakt per opdracht één concept (`POST` met `status: draft`), na eerst op de slug te zoeken, zodat er nooit een tweede ontstaat; de pagina en de routes in de planner volgen met M4-06.
- **Externe bronnen.** Schoolvakanties (regio midden en heel Nederland) leest de container `integratie-rijksoverheid` elke dag uit de open data van de rijksoverheid en geeft ze via `PUT /api/v1/bronnen/vakanties` door aan de planner; een vakantie van een bewerker, of een gelezen vakantie die een bewerker wijzigde of verwijderde, blijft ongemoeid, en de import verwijdert niets. Een storing komt als reden (`site_onbereikbaar`, `site_geweigerd`, `site_onleesbaar` of `site_leeg`) op `/status`. Evenementen in de stad (festival, braderie en jaarmarkt, dorpsfeest, plus de titels uit `BRON_TITELS`, standaard Big Rivers Festival) leest de container `integratie-uitdordrecht` eens per week van Uit Dordrecht en geeft ze via `PUT /api/v1/bronnen/evenementen` door, met dezelfde regels; na een start wacht hij eerst een week. De container `integratie-wordpress` leest de gepubliceerde evenementen en de keuzelijsten (categorieën, tags, locaties, organisatoren) van dajaks.nl, zonder inlog, van 1 januari van het vorige jaar tot 18 maanden vooruit; hij haalt elke minuut het leesverzoek op en leest bij een verzoek of na `LEES_INTERVAL` minuten, en geeft alles via `PUT /api/v1/site/activiteiten` door (de routes in de planner volgen met milestone 4, M4-02). Een lege lezing, een storing of een omleiding meldt hij als reden en hij geeft dan niets door. `testopstelling/wordpress/` is een WordPress met The Events Calendar en verzonnen evenementen om mee te proeven. De containers staan in `compose.dev.yml` en `docker-compose.yml` onder het profiel `integratie`, met een geheugengrens en een korte DNS-time-out; de stappen voor de server (netwerk `koppeling`, entrypoint `intern`, tokens) staan in `documentatie/beheer/installatie.md`.
- **Rollen en inloggen.** Beheerder, bewerker (plant en wijzigt alle activiteiten) en kijker. Een route is standaard geweigerd voor bewerker en kijker tot hij bewust in hun lijst staat (`app/rollen.py`), en een rolwijziging geldt bij het volgende verzoek. De eerste beheerder komt uit `flask gebruiker uitnodigen` en stelt via een eenmalige link een passkey of een wachtwoord met authenticator-app in. `flask gebruiker seed` maakt lokaal een beheerder, bewerker en kijker met verzonnen namen. Inloggen gaat met een passkey (één knop, zonder naam) of met wachtwoord en TOTP.
- **Profiel.** Elke rol beheert op `/profiel` de eigen inlogmethodes: een passkey of een wachtwoord met authenticator-app toevoegen of intrekken. Er blijft minstens één volledige methode over. Intrekken beëindigt de andere sessies; de eigen sessie blijft. Toevoegen en intrekken vragen een inlog van maximaal 10 minuten oud.
- **Accounts beheren.** Een beheerder nodigt op het scherm Accounts (`/gebruikers`) mensen uit, wijzigt een rol, blokkeert, deblokkeert, verwijdert en herstelt accounts. Een herstel wist het wachtwoord, het TOTP-geheim en de passkeys, beëindigt de sessies en geeft een eenmalige link. De laatste actieve beheerder blijft altijd bestaan, en elke handeling vraagt een inlog van maximaal 10 minuten oud. Het scherm toont een vergrendeld account (na vijf foute wachtwoorden) als Vergrendeld; herstellen heft de vergrendeling op. Kan geen beheerder meer inloggen, dan herstelt `flask gebruiker herstellen <naam>` vanaf de server.
- **Vaste gegevens.** Bewerkers en beheerders voegen vakanties en evenementen toe, wijzigen en verwijderen ze, en passen feestdagen aan (`/vakanties`, `/evenementen`, `/feestdagen`). Alleen de beheerder stelt wekelijkse tochten in (`/wekelijkse-tochten`). Een rij uit de import (de vakanties sinds M3-03, de evenementen sinds M3-05) die je wijzigt of verwijdert, overschrijft de import niet. De worker vult de feestdagen elke nacht aan tot 18 maanden vooruit. Elke wijziging komt in het planningslog. Een nieuwe, gewijzigde of verwijderde vakantie rekent de ideeën met overslaan direct opnieuw uit; een geïmporteerde vakantie doet dat bij de volgende run van de taak `ideeen`, die daarbij niets verwijdert. Wijzigen in `web` en de taak `ideeen` lopen na elkaar via één slot; komt het slot na 10 seconden niet vrij, of slaat een ander tegelijk op, dan volgt een melding (409) en is er niets opgeslagen.
- **Log en opschonen.** Elke wijziging staat in het log. Logregels gaan na 5 jaar weg; de naam van een organisator 5 jaar na de einddatum. Een beheerder leest het technische log op `/log` en bewerkers en beheerders het planningslog op `/planningslog` (beide nieuwste 50, bladeren per 50).
- **Robottokens.** Een beheerder ziet op `/tokens` de robottokens van de integratiecontainers (naam, rechten, whitelist, vervaldatum, laatst gebruikt, nooit waarde of hash) en trekt ze in met een recente inlog. Een token maak je op de server met `flask token robot <naam> --recht ...`; de waarde verschijnt één keer en de database bewaart een prefix en de SHA-256. De container `api` controleert ze: `GET /api/v1/ik` (contract in `app/api/openapi.yaml`) geeft naam, rechten en vervaldatum van het eigen token. De API is alleen bereikbaar via het entrypoint `intern` van Traefik, vanaf het netwerk `koppeling`, met een geheime proxykop; een geweigerde aanroep geeft 401 of 403 zonder reden en een logregel `api.geweigerd`. Traefik remt de aanroepen en weigert een body boven 3 MB, `api` boven 2 MB, ook als de body zonder lengte komt. Naast `GET /api/v1/ik` bestaan `PUT /api/v1/bronnen/vakanties` en `POST /api/v1/bronnen/rijksoverheid/lezen-mislukt` (recht `vakanties:importeren`), en `PUT /api/v1/bronnen/evenementen` en `POST /api/v1/bronnen/uitdordrecht/lezen-mislukt` (recht `evenementen:importeren`). De stappen om de API en de integratiecontainers op de server te zetten, met de proeven vanaf `koppeling`, staan in `documentatie/beheer/installatie.md`.
- **Uitrol.** Een productie-`docker-compose.yml` met `web`, `api`, `worker`, `migrate` en `db` achter de gedeelde Traefik: TLS 1.3, koppen met een strenge CSP, een rem op inloggen (30 per minuut per IP, alleen POST) en een toegangslog zonder querystring en zonder codes. Bij elke release bouwt GitHub Actions het image en scant het met Trivy vóór de push. `tests/proxy/draai.sh` voert de proeven van ADR-013 uit op een wegwerpstack. Back-up en terugzetten staan in `documentatie/beheer/back-up.md`.
- **Status.** `/status` en `/status.json` tonen voor een beheerder de versies, de hartslag van de worker, de laatste opschoning, de laatste lezing van de vakanties en van de evenementen en de schakelaar voor concepten, met een waarschuwing als de worker stil is, de opschoning of een lezing mislukte, de vakanties langer dan 3 dagen of de evenementen langer dan 8 dagen niet zijn gelezen of een robottoken binnen 31 dagen verloopt.

## Schermen

Alle schermen hebben verzonnen gegevens (beheerder Bram, bewerker Wies, kijker Kees). `tests/e2e/screenshots_readme.py` maakt ze opnieuw; de opdracht staat in `documentatie/beheer/lokaal-starten.md`.

![De kalender van december 2026 tot en met februari 2027: per maand een raster met gekleurde dagen voor feestdagen, schoolvakanties en activiteiten, en eronder een lijst met de activiteiten en hun waarschuwingen.](documentatie/afbeeldingen/kalender.png)

![Het dashboard als kijker: ideeën in de komende 8 weken, waarschuwingen in de komende 6 maanden en een tabel met het aantal activiteiten per maand en status.](documentatie/afbeeldingen/dashboard.png)

![Het formulier van de activiteit Toertocht Biesbosch met de waarschuwingen W4 (week van Kerst) en W6 (Kerstvakantie) bij het datumveld.](documentatie/afbeeldingen/activiteit-met-waarschuwing.png)

![De statuspagina voor een beheerder: geen waarschuwingen, de versies, de hartslag van de worker, de laatste opschoning en lezingen, en de robottokens van de integratiecontainers.](documentatie/afbeeldingen/status.png)

![De kalender op een scherm van 360 pixels breed: het raster van december 2026 met de lijst van de maand eronder.](documentatie/afbeeldingen/kalender-mobiel.png)

## Architectuur

Python, Flask, Gunicorn en PostgreSQL in docker-compose, achter de gedeelde Traefik. De containers zijn `web`, `api`, `worker`, `migrate` en `db`, plus een integratiecontainer per extern systeem: `integratie-rijksoverheid`, `integratie-uitdordrecht` en `integratie-wordpress` (ADR-012). Die praten alleen met de API van de planner. De besluiten staan in `docs/architecture/adr/`, met een overzicht in de `README.md` daar.

```mermaid
flowchart LR
    browser(["Browser van een lid of beheerder"])

    subgraph traefik["Gedeelde Traefik, eigen stack"]
        ep_web["entrypoint web :80"]
        ep_sec["entrypoint websecure :443"]
        ep_int["entrypoint intern :8081"]
    end

    subgraph achterkant["Netwerk achterkant, intern"]
        web["web"]
        api["api"]
        worker["worker"]
        migrate["migrate, draait eerst"]
        db[("db, PostgreSQL")]
    end

    subgraph integratie["Integratiecontainers, profiel integratie"]
        rijksoverheid["integratie-rijksoverheid"]
        uitdordrecht["integratie-uitdordrecht"]
        wordpress["integratie-wordpress"]
    end

    bron_rijk(["opendata.rijksoverheid.nl, schoolvakanties"])
    bron_uit(["uitdordrecht.com, evenementen"])
    bron_wp(["dajaks.nl, WordPress, evenementen"])

    browser -->|"https"| ep_sec
    browser -->|"http, alleen omleiding"| ep_web
    ep_sec -->|"voorkant"| web
    ep_int -->|"voorkant, alleen /api/v1/"| api
    web --> db
    api --> db
    worker --> db
    migrate --> db

    rijksoverheid -->|"koppeling"| ep_int
    uitdordrecht -->|"koppeling"| ep_int
    rijksoverheid -->|"buiten"| bron_rijk
    uitdordrecht -->|"buiten"| bron_uit
    wordpress -->|"koppeling"| ep_int
    wordpress -->|"buiten"| bron_wp
```

`web` en `api` staan op `voorkant` en `achterkant`; `worker`, `migrate` en `db` alleen op `achterkant`, dat intern is. Elke dienst heeft een eigen databaserol; `migrate` draait eerst, als eigenaar. Browsers komen binnen op `websecure`; het entrypoint `web` (poort 80) leidt alleen om naar https. De integratiecontainers starten niet vanzelf (profiel `integratie`), hebben geen databaserol en geen applicatiecode. Ze bereiken `api` alleen via het entrypoint `intern` op `koppeling` en gaan via `buiten` naar hun bron. `buiten` beperkt het uitgaande verkeer niet: dat een container alleen zijn eigen `BRON_URL` aanroept, doet de code (#145). `integratie-wordpress` leest dajaks.nl zonder inlog (ADR-012); concepten klaarzetten volgt later in milestone 4.

## Documentatie

- Gebruikershandleiding: `documentatie/gebruikers/handleiding.md`
- Lokaal starten en testen: `documentatie/beheer/lokaal-starten.md`
- Installatie en beheer: `documentatie/beheer/installatie.md`
- De bestaande planning importeren: `documentatie/beheer/importeren.md`
- Back-up en terugzetten: `documentatie/beheer/back-up.md`
- Log en status lezen: `documentatie/beheer/log-en-status.md`
- Robottokens maken en intrekken: `documentatie/beheer/tokens.md`
- De integratiecontainers voor de vakanties en de evenementen: `documentatie/beheer/integratiecontainers.md`; de testopstelling: `testopstelling/wordpress/README.md`
- Pakketten en images bijwerken: `documentatie/beheer/bijwerken.md`
- Beoordeling van inloggen, sessies en rechten vóór de uitrol: `documentatie/beheer/beoordeling-inloggen-en-rechten.md`
- Beoordeling van robottokens en de API vóór de uitrol: `documentatie/beheer/beoordeling-tokens-en-api.md`
- Beoordeling van de koppeling met WordPress (account, applicatiewachtwoord en conceptstroom) vóór het proefconcept: `documentatie/beheer/beoordeling-koppeling-wordpress.md`
- Wijzigingen per release: `CHANGELOG.md`

## Licentie

EUPL-1.2, zie `LICENSE`. Een deel van de code komt uit [botenloodsbeheer](https://github.com/reinoud/botenloodsbeheer), onder dezelfde licentie.
