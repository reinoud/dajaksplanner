# Integratiecontainers

Een integratiecontainer leest één extern systeem en geeft het door aan de API van de planner (ADR-012, ADR-017). Hij heeft geen databaserol, geen applicatiecode en alleen de standaardbibliotheek van Python. Deze pagina beschrijft `integratie-rijksoverheid`, die de schoolvakanties leest, `integratie-uitdordrecht`, die de evenementen van Uit Dordrecht leest, en `integratie-wordpress`, die dajaks.nl leest (onderaan, met de kant van de planner bij [De site dajaks.nl lezen](#de-site-dajaksnl-lezen-kant-van-de-planner)). Ze gebruiken hetzelfde image; `BRON` kiest wat hij leest.

De uitrol op de server (het netwerk `koppeling`, het entrypoint `intern` van Traefik en de proeven) staat in [Installatie](installatie.md#integratiecontainers-op-de-server). De containers starten alleen met het profiel `integratie`.

## Wat de container doet

- Hij leest `https://opendata.rijksoverheid.nl` (`BRON_URL`) elke dag (`LEES_INTERVAL` 1440 minuten) en direct na een start. Hij begint bij het schooljaar van vandaag (een schooljaar begint in augustus) en vraagt elk volgend schooljaar op tot de eerste 404. Dat is het einde, geen storing.
- Hij neemt de vakanties met regio `midden` of `heel Nederland`. Tijden in UTC rekent hij om naar Nederlandse tijd en hij neemt de datum: `2027-01-03T22:59:00.000Z` is 3 januari. `van` en `tot` tellen allebei mee.
- Hij leest eerst alle schooljaren en geeft daarna elk schooljaar apart door met `PUT /api/v1/bronnen/vakanties`. Bij een storing geeft hij dus niets door en verandert er niets.
- Hij volgt geen omleidingen, wacht hooguit 20 seconden en leest hooguit 20 MB per antwoord. Hij draait zonder root (uid 10001) en alleen-lezen, met `cap_drop: ALL`.
- Hij heeft een geheugengrens van 1200 MB (`mem_limit`), zonder swap erboven (`memswap_limit` gelijk), en hooguit één CPU (`cpus: 1`). Een antwoord van 20 MB met kleine JSON-objecten gaf bij een meting een piek van 580 MB. Bereikt hij de grens, dan stopt de kernel de container (OOM, exitcode 137) en start `restart: unless-stopped` hem opnieuw. `integratie-rijksoverheid` leest dan direct weer en loopt vast in een lus als de bron zo groot blijft; `/status` waarschuwt na 3 dagen. Zie [Als de lezing mislukt](#als-de-lezing-mislukt).
- Zijn DNS-opzoeking wacht hooguit 2 seconden per poging en doet er 2 (`dns_opt: timeout:2, attempts:2`; het image gebruikt glibc, dus Python leest ze uit `/etc/resolv.conf`). Een hangende opzoeking valt zo binnen de grens van 20 seconden.
- Hij bereikt alleen `api`, via het entrypoint `intern` van Traefik (`API_URL`, standaard `http://traefik:8081/api/v1`), en op het netwerk `buiten` roept hij alleen zijn eigen bron aan (`BRON_URL`). Dat doet de code; het netwerk `buiten` laat ook ander uitgaand verkeer toe.

## Wat de planner met de vakanties doet

| Herkomst in de planner | Wat de import doet |
|------------------------|--------------------|
| `hand` (door een bewerker ingevoerd) | Raakt hem niet. Een vakantie met dezelfde naam komt er naast te staan |
| `import` (gelezen en niet gewijzigd) | Werkt hem bij als naam, begin of einde verschilt |
| `aangepast` (gelezen en daarna door een bewerker gewijzigd) | Slaat hem over |
| `verwijderd` (gelezen en daarna door een bewerker verwijderd) | Slaat hem over; de kalender toont hem niet |

De import voegt toe en werkt bij, en verwijdert niets. Een vakantie die de rijksoverheid later intrekt, blijft staan tot een bewerker haar verwijdert. De sleutel van een vakantie is het schooljaar plus de naam in kleine letters; krijgt een vakantie een andere naam, dan komt er een nieuwe rij naast de oude.

De API controleert wat binnenkomt: de vorm, `van` niet na `tot`, een naam van 1 tot 100 tekens zonder besturingstekens, hooguit 100 vakanties per aanroep, en een vakantie binnen het venster van haar schooljaar (`van` vanaf 1 juli van het eerste jaar, `tot` tot en met 30 september van het tweede jaar). Een ongeldige rij telt als ongeldig en de rest gaat door. Een naam is platte tekst; de pagina's coderen hem bij het tonen. Het resultaat staat als aantallen (ontvangen, nieuw, bijgewerkt, overgeslagen, ongeldig) in `taakrun`, per aanroep één run, niet als logregel per rij. Een rij zonder verschil telt als overgeslagen.

## Instellingen

| Variabele | Waarde voor `integratie-rijksoverheid` | Betekenis |
|-----------|----------------------------------------|-----------|
| `BRON` | `rijksoverheid` | Welke bron de container leest; een andere waarde stopt hem met een melding |
| `BRON_URL` | `https://opendata.rijksoverheid.nl` | Het adres van de bron, zonder pad |
| `LEES_INTERVAL` | `1440` | Minuten tussen twee lezingen, minstens 1 |
| `API_URL` | `http://traefik:8081/api/v1` (standaard) | Het adres van de API op het entrypoint `intern` |
| `API_TOKEN_FILE` | `/run/secrets/api_token` (standaard) | Het bestand met het robottoken; de container leest het bij elke aanroep opnieuw |

De compose zet `BRON`, `BRON_URL` en `LEES_INTERVAL`; de rest zijn de standaardwaarden (ADR-009).

## Het token

1. Maak het token op de server in `web`: `docker compose exec web flask token robot integratie-rijksoverheid --recht vakanties:importeren`. De waarde verschijnt één keer (zie [Robottokens](tokens.md)). De standaardwhitelist is `KOPPELNET`.
2. Zet de waarde in `secrets/api_token_rijksoverheid`, naast `docker-compose.yml`, zonder de waarde in je shellgeschiedenis te zetten:

   ```
   mkdir -p secrets && chmod 0700 secrets
   read -rs TOKEN
   ```

   Plak bij de tweede opdracht alleen de waarde (`djp_…`) en druk op Enter; je ziet niets verschijnen. Plak deze opdrachten één voor één: plak je ze als blok, dan leest `read` de volgende regel als token. Daarna:

   ```
   printf '%s' "$TOKEN" > secrets/api_token_rijksoverheid && unset TOKEN
   chmod 0644 secrets/api_token_rijksoverheid
   tr -d '[:space:]' < secrets/api_token_rijksoverheid | wc -c
   ```

   De laatste opdracht hoort `64` te tonen. Een spatie of regeleinde die met het plakken meekwam, is onschadelijk: de container haalt die weg.

   Het bestand moet leesbaar zijn voor uid 10001, want compose mount het zoals het op de host staat. De map `secrets/` blijft `0700`, zodat anderen op de host het bestand niet bereiken. `secrets/` staat in `.gitignore`.
3. Het token verloopt na 365 dagen (`--dagen` past dat aan, hooguit 1095). `/status` waarschuwt 31 dagen van tevoren. Een nieuw token zet je in hetzelfde bestand; de container leest het bij de volgende aanroep.

## Starten en controleren (lokaal)

```
docker compose -f compose.dev.yml --profile integratie up -d --build integratie-rijksoverheid
docker compose -f compose.dev.yml --profile integratie logs integratie-rijksoverheid
```

Het log noemt per aanroep het pad en de status: `Doorgegeven aan de planner: /bronnen/vakanties, status 200`. Het log bevat nooit het token, een adres of tekst uit een antwoord van de bron; bij een fout staat alleen de soort fout. Open daarna `/status` als beheerder: **Laatste lezing vakanties** toont het tijdstip, `geslaagd` en de aantallen van de laatste aanroep. De vakanties staan onder **Vakanties**. `docker compose ps -a` toont de container ook als hij gestopt is.

Op de server start je hem met `docker compose --profile integratie up -d integratie-rijksoverheid` (met `compose.images.yml` haalt `docker compose --profile integratie pull` de images binnen; zie [Installatie](installatie.md#integratiecontainers-op-de-server)).

## Als de lezing mislukt

De container meldt een storing met `POST /api/v1/bronnen/rijksoverheid/lezen-mislukt` en een reden uit een vaste lijst. De reden staat op `/status` en in `taakrun` (`foutmelding`), nooit een tekst uit het antwoord van de bron of een waarde uit de omgeving van de container.

| Reden | Wanneer | Wat je doet |
|-------|---------|-------------|
| `site_onbereikbaar` | Time-out, verbroken verbinding of een 5xx van de bron | Meestal niets: de container probeert het de volgende dag opnieuw. Duurt het dagen, kijk dan of de bron bereikbaar is |
| `site_geweigerd` | Een andere status dan 200 of 404, ook een omleiding | Kijk of de bron zijn adres wijzigde en pas `BRON_URL` aan |
| `site_onleesbaar` | Het antwoord is geen geldige lijst van vakanties, een ander schooljaar dan gevraagd, of groter dan 20 MB | De bron veranderde van opzet; meld het aan de ontwikkelaar |
| `site_leeg` | Geen enkel schooljaar, of een schooljaar zonder vakantie voor midden en heel Nederland | De rijksoverheid publiceert nog niet; wacht af. De andere schooljaren zijn wel doorgegeven |

Kan de container de planner zelf niet bereiken (het token is verlopen of ingetrokken, de API staat uit, een verkeerde `API_URL`), dan kan hij ook niets melden. Het log noemt dan "De planner is niet bereikt" met de soort fout, en `/status` waarschuwt na 3 dagen dat de vakanties niet zijn gelezen. Antwoordt de planner wel maar weigert hij, dan staat er een waarschuwing in het log in plaats van "Doorgegeven aan de planner" (#146):

| Regel in het log | Betekenis | Wat je doet |
|---|---|---|
| `De planner weigerde de aanroep: <pad>, status 401; controleer het token op /tokens` | Het token is verlopen, ingetrokken of onbekend, of het adres van de container staat niet in de whitelist | Kijk op `/tokens`; maak zo nodig een nieuw token en zet het in het tokenbestand |
| `De planner weigerde de aanroep: <pad>, status 403; controleer het token op /tokens` | Het token mist het recht, zoals `vakanties:importeren` of `evenementen:importeren` | Kijk op `/tokens` naar de rechten van het token |
| `De planner wees de invoer af: <pad>, status 422` | De planner keurde de gelezen gegevens af | Meld het aan de ontwikkelaar; het technisch log van de planner noemt de reden |
| `De planner gaf een fout: <pad>, status <status>` | Een andere fout van de planner, zoals 500 | Kijk in het technisch log van de planner |

Weigert de planner de melding van een mislukte lezing, dan staat in de regel de reden (zoals `site_leeg`) in plaats van het pad. Het log bevat nooit het token of tekst uit het antwoord van de planner.

Loopt de container in een OOM-lus (zie de geheugengrens hierboven), dan meldt hij niets, want de kernel stopt hem voordat hij kan melden. Je ziet het aan een oplopend aantal herstarts: draai de opdracht twee keer, een paar minuten na elkaar. `OOMKilled` staat alleen op `true` zolang hij herstart; draait hij weer, dan zet Docker het terug op `false`:

```sh
docker inspect --format '{{.State.OOMKilled}} {{.RestartCount}}' $(docker compose ps -q integratie-rijksoverheid)
```

Stop hem dan met `docker compose --profile integratie stop integratie-rijksoverheid` en meld het aan de ontwikkelaar: de bron is groter geworden dan de grens.

## Een proef met een draaiende container

`tests/proxy/draai.sh` start een wegwerpstack met de container, een nepbron en een losse Traefik, en toetst dat de container via `intern` aanroept, zonder root en alleen-lezen draait, geen omleiding volgt en geen nepgeheim uit zijn omgeving in zijn log, `taakrun` of de database laat komen (zie [bijwerken](bijwerken.md#proxyproeven)).

## Evenementen van Uit Dordrecht

`integratie-uitdordrecht` leest de evenementen van Uit Dordrecht, een site met The Events Calendar, zonder account (ADR-017). Hij gebruikt hetzelfde image, dezelfde grenzen en dezelfde redenen bij een storing als `integratie-rijksoverheid`, met een eigen token en alleen het recht `evenementen:importeren`.

- Hij leest hooguit eens per week. Een `LEES_INTERVAL` onder 10080 minuten wordt 10080. Na een start, ook na een herstart, wacht hij eerst een volle week; het log zegt dan `De eerste lezing volgt over 10080 minuten`.
- Hij leest `/wp-json/tribe/events/v1/events` per categorie uit `BRON_CATEGORIEEN`, van vandaag tot ten minste 18 maanden vooruit, alle pagina's (hooguit 20 van 50 evenementen per categorie).
- Daarnaast zoekt hij elke titel uit `BRON_TITELS` (`search=<titel>`, hetzelfde venster en dezelfde pagina's) en neemt alleen een evenement mee waarvan de titel gelijk is aan die uit de instelling, na `&amp;` omzetten, samenvoegen van spaties en zonder verschil in hoofdletters. "Big Rivers Festival" komt zo mee, "Big Rivers presents: …" niet.
- Een evenement dat via een categorie en een titel binnenkomt, of in twee categorieën staat, stuurt hij één keer door. Een categorie zonder evenementen is geen storing. Zijn alle categorieën leeg, dan stuurt hij een lege lijst: een geslaagde lezing met nul aantallen in `taakrun`, zonder waarschuwing op `/status`. Er verandert dan niets.
- Hij neemt per evenement het id (`bron_id`), de titel als platte tekst (`&amp;` wordt `&`), ingekort tot 100 tekens (de eerste 99 en `…`) zodat een lang evenement niet wegvalt, en de begin- en eindtijd in UTC (`utc_start_date`, `utc_end_date`), omgerekend naar Nederlandse tijd. Een evenement van de hele dag op 5 juni 2027 loopt van `2027-06-04 22:00:00` tot `2027-06-05 21:59:59` UTC en wordt 5 juni.
- Hij geeft alles door met `PUT /api/v1/bronnen/evenementen`, in aanroepen van hooguit 1000 evenementen. De sleutel in de planner is `uitdordrecht:<bron_id>`. Een nieuw evenement telt als zeker. Voor herkomst, bijwerken en overslaan gelden dezelfde regels als bij de vakanties.

| Variabele | Waarde voor `integratie-uitdordrecht` | Betekenis |
|-----------|---------------------------------------|-----------|
| `BRON` | `uitdordrecht` | |
| `BRON_URL` | `https://uitdordrecht.com` (in compose `UITDORDRECHT_URL`) | Het adres van de site, zonder pad |
| `BRON_CATEGORIEEN` | `festival,braderie-en-jaarmarkt,dorpsfeest` | Slugs van The Events Calendar, gescheiden door komma's; alleen kleine letters, cijfers en `-`. Een andere waarde stopt de container met een melding |
| `BRON_TITELS` | `Big Rivers Festival` | Titels van evenementen die ook gelezen worden, gescheiden door puntkomma's (een titel kan een komma bevatten). Spaties, tabs en harde spaties worden één spatie. Leeg betekent niet zoeken. Een titel van meer dan 100 tekens of met een stuurteken stopt de container met een melding. Zet de waarde in `.env` tussen aanhalingstekens, zoals `BRON_TITELS="Big Rivers Festival;Ander festival"`, vanwege de spaties en de `;` |
| `LEES_INTERVAL` | `10080` | Minuten tussen twee lezingen, minstens 10080 |

Het token maak je zoals hierboven, met `flask token robot integratie-uitdordrecht --recht evenementen:importeren`, in `secrets/api_token_uitdordrecht`. Lokaal start je hem met `docker compose -f compose.dev.yml --profile integratie up -d --build integratie-uitdordrecht`.

Een titel toevoegen of wijzigen gaat zonder release: pas `BRON_TITELS` in `.env` aan en maak de container opnieuw aan met `docker compose --profile integratie up -d integratie-uitdordrecht` (`docker compose restart` leest `.env` niet opnieuw). De container wacht dan weer een week voor de eerste lezing; wil je een titel direct, draai een eenmalige lezing (zie hieronder). Een evenement dat niet komt, controleer je met de titel op Uit Dordrecht: die moet gelijk zijn aan de titel in de instelling.

Een onbekende categorie geeft bij The Events Calendar een 400, dus `site_geweigerd`: controleer dan `BRON_CATEGORIEEN`. Een 404 is hier geen einde maar ook `site_geweigerd`. Een antwoord dat de container niet kan verwerken, zoals een datum in het jaar 9999, geeft `site_onleesbaar`; elke andere onverwachte fout bij het lezen ook, voor beide containers, met in het log alleen de soort fout. `/status` toont **Laatste lezing evenementen** en waarschuwt bij een mislukte lezing of een lezing van meer dan 8 dagen geleden. Na een herstart kan die waarschuwing verschijnen tot de eerste lezing een week later.

Voor proeven zonder Uit Dordrecht staat in `testopstelling/wordpress/` een WordPress met The Events Calendar en verzonnen evenementen, alleen op 127.0.0.1 (zie de README daar). `tests/proxy/draai.sh` toetst de draaiende container tegen een nepbron.

## dajaks.nl lezen (integratie-wordpress)

`integratie-wordpress` leest de gepubliceerde evenementen van dajaks.nl (The Events Calendar), zonder account en alleen lezend (ADR-012). Hij gebruikt hetzelfde image en dezelfde grenzen (geen omleidingen, 20 seconden, 20 MB, geen root, alleen-lezen) en heeft een eigen token met het recht `site:importeren`. De routes in de planner (`GET /api/v1/site/leesverzoek`, `PUT /api/v1/site/activiteiten` en `POST /api/v1/bronnen/wordpress/lezen-mislukt`) staan hieronder bij de kant van de planner. Met een account en een wachtwoord zet hij ook concepten klaar (zie [Concepten klaarzetten](#concepten-klaarzetten-integratie-wordpress)); zonder die twee leest hij alleen.

- Hij leest direct na de start. Daarna vraagt hij elke minuut `GET /api/v1/site/leesverzoek`. Een beheerder die op de pagina **Klaar voor de site** een lezing aanvraagt, zet dat verzoek klaar; de container leest dan binnen een minuut. Zonder verzoek leest hij vanzelf na `LEES_INTERVAL` minuten (standaard 60). Lukt het ophalen van het verzoek niet, dan logt hij alleen de soort fout en probeert hij het een minuut later opnieuw.
- Hij leest `/wp-json/tribe/events/v1/events` van 1 januari van het vorige jaar tot 18 maanden vooruit, alle pagina's van 50 (hooguit 42 pagina's), en daarna de categorieën, tags, locaties en organisatoren van dezelfde API. De keuzelijsten vraagt hij met `hide_empty=0`, zodat ook een categorie zonder evenementen erin staat; een keuzelijst van meer dan 1000 items geeft `site_onleesbaar`, net als meer dan 2000 evenementen of meer dan 32 MiB aan antwoorden van de site in één lezing (voor het geheugen van de container). Een evenement dat buiten het venster valt, laat hij weg, ook als de site het geeft.
- Per evenement geeft hij het `wp_id`, de titel (HTML gedecodeerd, ingekort tot 100 tekens), het niveau (het aantal kano-tekens vooraan in de titel, met of zonder spaties ertussen, hooguit 3; de tekens gaan uit de titel), begin en eind in de tijd van Amsterdam, `hele_dag`, de beschrijving (platte tekst, ingekort tot 2000 tekens; tekens die de planner niet aanneemt, zoals `&shy;` of de verbinding in een emoji, gaan eruit, ook uit de namen in de keuzelijsten), de `wp_id` van de locatie en van de eerste organisator, de `wp_id` van de categorieën en tags, en de link als die met `https://` begint. Een evenement waarvan een veld niet te lezen is, gaat toch mee met wat er wel is; de planner telt het dan als ongeldig.
- Alles gaat in één aanroep naar `PUT /api/v1/site/activiteiten`. Zonder evenementen in het venster meldt hij `site_leeg` en gaat er niets door.

| Gebeurt | Reden bij `lezen-mislukt` |
|---------|---------------------------|
| Geen evenementen in het venster | `site_leeg` |
| Time-out, verbroken verbinding of een 5xx van de site | `site_onbereikbaar` |
| 401 of 403 van de site | `site_geweigerd` |
| Een omleiding, een andere fout van de site, een onleesbaar antwoord, een te groot antwoord, meer dan 2000 evenementen (de container stopt na de pagina waarop de grens overschreden wordt), meer dan 32 MiB aan antwoorden in één lezing of een body voor de planner van meer dan 2 MiB (2097152 bytes) | `site_onleesbaar` |

Er gaat bij een storing nooit een halve lijst door. De body gaat als UTF-8 naar de planner en blijft onder 2 MiB; de container meet hem vóór het versturen en stuurt bij een grotere body niets. De 413 van de planner blijft het vangnet.

| Variabele | Waarde voor `integratie-wordpress` | Betekenis |
|-----------|------------------------------------|-----------|
| `BRON` | `wordpress` | |
| `BRON_URL` | `https://dajaks.nl`; in `compose.dev.yml` `WORDPRESS_URL`, standaard de testopstelling (`http://host.docker.internal:8090`) | Het adres van de site, zonder pad |
| `LEES_INTERVAL` | `60` | Minuten tussen twee lezingen zonder verzoek, minstens 1 |
| `WP_GEBRUIKER` | leeg | De gebruikersnaam van het account voor de concepten, zonder dubbele punt of stuurteken (anders stopt de container bij het starten). Leeg betekent alleen lezen; de container opent dan het wachtwoordbestand niet. In de compose komt hij uit `.env` |
| `WP_APP_WACHTWOORD_FILE` | `/run/secrets/wp_app_wachtwoord` | Het bestand met het applicatiewachtwoord. De container leest het elke ronde opnieuw; een leeg bestand betekent alleen lezen |
| `WP_WACHTWOORD_BESTAND` | `./docker/geen-wachtwoord` | Alleen in `.env` voor de compose: het bestand op de host dat als secret `wp_app_wachtwoord` in de container komt, zoals `./secrets/wp_app_wachtwoord`. De standaard is een leeg bestand in de repository |

Het token maak je zoals bij de vakanties, met `flask token robot integratie-wordpress --recht site:importeren`, in `secrets/api_token_wordpress`. Lokaal proef je het lezen tegen `testopstelling/wordpress/` (zie de README daar): de dev-stack leest die standaard (`WORDPRESS_URL` leeg). Op dajaks.nl zelf start je hem pas na akkoord van de stakeholder.

## Concepten klaarzetten (integratie-wordpress)

De container maakt voor elke open opdracht één concept in The Events Calendar (ADR-012, Concepten). De routes in de planner die de opdrachten geven (`GET /api/v1/site/concepten` en `POST /api/v1/site/concepten/<id>/resultaat`) volgen met M4-06; zonder die routes geeft de container een waarschuwing per minuut en maakt hij niets. Het robottoken van de container hoort naast `site:importeren` ook `concepten:verwerken` te hebben (ADR-012, Grenzen); zonder dat recht geeft de planner een 403 en logt de container elke minuut een waarschuwing.

**Wanneer hij het doet.** Elke minuut, na het leesverzoek, en alleen als `WP_GEBRUIKER` gevuld is en het wachtwoordbestand tekst bevat. Zonder een van beide leest hij alleen. De server heeft het wachtwoordbestand nog niet: de compose gebruikt dan een leeg bestand uit de repository (`docker/geen-wachtwoord`), zodat de dienst start met `WP_GEBRUIKER` leeg. Het wachtwoord komt met M4-12.

**Het account en het wachtwoord.** De container logt in met een eigen account in WordPress met de rol Medewerker. Dat account kan concepten maken en lezen, niet publiceren en niet de concepten van anderen zien. Maak het applicatiewachtwoord in WordPress onder het profiel van dat account (Gebruikers, Profiel, Applicatiewachtwoorden). Zet het wachtwoord op één regel in `secrets/wp_app_wachtwoord` (mode 0600, leesbaar voor uid 10001) en zet in `.env`:

```
WP_GEBRUIKER=<gebruikersnaam van het account>
WP_WACHTWOORD_BESTAND=./secrets/wp_app_wachtwoord
```

Daarna `docker compose --profile integratie up -d integratie-wordpress`. Het bestand mag niet leeg zijn en niet uit twee regels bestaan, en het mag alleen leesbare ASCII-tekens bevatten; anders slaat de container de ronde over en logt hij `Het wachtwoordbestand is onbruikbaar`. Een nieuw wachtwoord pakt hij bij de volgende ronde op, zonder herstart. Wijzig `WP_GEBRUIKER` je, dan is `up -d` nodig.

**Wat hij per opdracht doet.** Eerst zoekt hij een concept met de slug `planner-<kenmerk>` van het eigen account (`GET /wp-json/wp/v2/tribe_events?slug=...&status=any&context=edit`). Staat er een, dan meldt hij dat concept als gelukt en maakt hij niets. Staat er geen, dan doet hij één `POST` naar `/wp-json/tribe/events/v1/events` met `status: draft`, de slug, de titel en omschrijving HTML-gecodeerd, de kano-tekens van het niveau vóór de titel en de keuzes als gehele getallen. Dat is de enige schrijfaanroep naar WordPress die de container kent; een test bewaakt dat. Hij wijzigt of verwijdert daarna niets in WordPress.

| Antwoord van WordPress | Wat de container meldt aan de planner |
|------------------------|---------------------------------------|
| Zoeken: een concept gevonden | `gelukt` met het `wp_id` van dat concept |
| Zoeken: meer dan één concept met die slug | `onzeker`, `site_onleesbaar` |
| Zoeken: één concept met een andere slug dan `planner-<kenmerk>` | `onzeker`, `site_onleesbaar` |
| Zoeken: een fout, ook 401, 403, 5xx of een time-out | Niets; de ronde stopt en de volgende ronde begint opnieuw bij het zoeken |
| Maken: 2xx met een id | `gelukt` met dat id, ook als de status van het concept niet `draft` is |
| Maken: 2xx zonder bruikbaar id, of een antwoord boven 20 MB | `onzeker`, `site_onleesbaar` |
| Maken: 401 of 403 | `mislukt`, `site_geweigerd` |
| Maken: een andere 4xx dan 408 en 429, of een omleiding (die volgt hij niet) | `mislukt`, `site_onleesbaar` |
| Maken: 408, 429, 5xx, time-out of verbroken verbinding, bij de eerste of de tweede `POST` van de opdracht | Niets; de opdracht blijft open, de volgende ronde zoekt eerst en vindt het concept als WordPress het toch maakte |
| Maken: dezelfde fouten bij de derde `POST`, en elke ronde daarna zolang de opdracht open staat | `onzeker`, `site_onleesbaar`; de container maakt niets meer voor deze opdracht |

De container telt per opdracht de `POST`'s, wat de site ook antwoordt; een ronde waarin het zoeken faalt, stuurt er geen en telt niet. Zo ontstaan er hooguit drie concepten voor één opdracht als het zoeken een bestaand concept niet vindt. Meldt de planner het resultaat met 200, of staat de opdracht niet meer open, dan begint de teller weer bij nul. Neemt de planner de melding niet aan, dan blijft de teller staan en volgt geen vierde `POST`. Bij `onzeker` kijkt een beheerder in WordPress welke concepten er zijn en verwijdert de dubbele met de hand. De teller staat in het geheugen: na een herstart van de container begint hij opnieuw.

Na elk resultaat dat geen `gelukt` is, stopt de ronde. Dat geldt ook als de planner het resultaat niet met 200 beantwoordt, of als een opdracht een ongeldige vorm heeft. De opdracht blijft dan open. Een beheerder zet een mislukte of onzekere opdracht op **Klaar voor de site** opnieuw open; het kenmerk blijft gelijk, dus een concept dat WordPress toch maakte, wordt gevonden en niet dubbel gemaakt.

**Wat in de log staat.** Per ronde alleen wat er gebeurde, zonder titels, beschrijvingen, antwoorden van WordPress of het wachtwoord:

| Logregel | Betekenis |
|----------|-----------|
| `Resultaat doorgegeven: opdracht 7 gelukt, status 200` | Het resultaat van opdracht 7 is bij de planner (de uitkomst en de status van de planner) |
| `Opdracht 7: WordPress gaf geen bruikbaar antwoord` | Zoeken gaf een fout, of maken gaf een 5xx of een time-out; de opdracht blijft open (na drie `POST`'s volgt `onzeker`) |
| `Opdracht 7 heeft een ongeldige vorm` | De planner gaf een opdracht die niet aan het contract voldoet (ADR-012); de ronde stopt. Staat er `zonder id`, dan was ook het id onbruikbaar |
| `De lijst met concepten is onbruikbaar (dict)` | De planner gaf geen lijst, of meer dan 100 opdrachten; er volgt geen ronde |
| `Het wachtwoordbestand is onbruikbaar: het hoort één regel te zijn` | Het bestand heeft twee regels of een teken dat geen gewoon ASCII is |
| `De ronde voor concepten is gestopt (FileNotFoundError)` | Een fout die de container niet voorzag; alleen het soort fout staat erbij. `FileNotFoundError` betekent dat het wachtwoordbestand ontbreekt |

Het wachtwoord, de inlogkop en antwoorden van WordPress staan nooit in de log, in een melding aan de planner of in `taakrun`. Een weigering van de planner (401, 403, 404, 422 of 500) logt de status, zoals bij het lezen.

Lokaal proef je dit met `uv run python testopstelling/wordpress/proef_concepten.py` (zie de README daar). Op dajaks.nl zelf gebeurt er niets zonder akkoord van de stakeholder.

## De eerste lezing van Uit Dordrecht

Na een start wacht `integratie-uitdordrecht` een week voor hij leest. Wil je de eerste lezing direct, draai dan één lezing met een eenmalige container en start de dienst daarna gewoon. `tests/proxy/draai.sh` doet hetzelfde (zoek `lees_en_stuur`):

```sh
docker compose --profile integratie run --rm --no-deps integratie-uitdordrecht python -c 'import logging, os, sys
from datetime import date
from integratie.__main__ import instellingen, lees_en_stuur
logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
lees_en_stuur(instellingen(os.environ), date.today())'
```

De regel `Doorgegeven aan de planner: /bronnen/evenementen, status 200` in de uitvoer toont dat het gelukt is; op `/status` staat dan **Laatste lezing evenementen**. Daarna start je de dienst met `docker compose --profile integratie up -d integratie-uitdordrecht`. De eenmalige container heeft dezelfde grenzen als de dienst (netwerken, geheugen, DNS).

## De site dajaks.nl lezen (kant van de planner)

De container `integratie-wordpress` (hierboven) roept deze routes aan (ADR-012, `app/api/openapi.yaml`). Ze vragen het recht `site:importeren`.

| Aanroep | Wat de planner doet |
|---------|---------------------|
| `GET /api/v1/site/leesverzoek` | Haalt het leesverzoek van een beheerder op en verwijdert het: `{"aangevraagd": true}`, daarna `false`. De beheerder vraagt het aan met **Lees de site nu** op **Klaar voor de site**. Zet op deze route nooit een retry-middleware in Traefik: een herhaald verzoek vindt het verzoek niet meer |
| `PUT /api/v1/site/activiteiten` | Neemt de gepubliceerde evenementen over, zie hieronder |
| `POST /api/v1/bronnen/wordpress/lezen-mislukt` | Legt een mislukte lezing vast met een reden uit dezelfde lijst als bij de andere bronnen |

**Wat `PUT /site/activiteiten` doet.** WordPress is leidend. Een bekend `wp_id` wordt bijgewerkt (naam, datum, tijden, beschrijving, niveau, categorieën, tags, locatie, organisator, `wekelijks`) en krijgt status `op_de_site`; was de status `concept`, dan telt dat als gepubliceerd. Een onbekend `wp_id` wordt een nieuwe activiteit met status `op_de_site`, soort `overig` en een lege commissie; de planner toont "van de site". Een bekende activiteit met een begindatum in het venster (`van` tot en met `tot`) die de site niet meer geeft, krijgt `van_site_weg_op` met de datum van vandaag en blijft bestaan. Geeft de site haar weer, dan wordt die datum leeg. Alleen de categorie `clubtochten` (naam in kleine letters, via de keuzelijst van dezelfde aanroep) maakt een activiteit wekelijks: kalender, dashboard en waarschuwingen slaan haar over. De vier keuzelijsten (categorieën, tags, locaties, organisatoren) worden in dezelfde transactie vervangen. Een activiteit die buiten het venster begint of in een jaar buiten 2000 tot en met 2100, telt als ongeldig. Categorieën, tags, locatie en organisator bewaart de API als `wp_id`, ook als het id niet in de keuzelijsten staat (de planner toont het dan als "niet meer op de site"); de link controleert ze en bewaart ze niet.

**Grenzen.**
- Ontvangt de API minder dan de helft van de bekende activiteiten in het venster (ongeldige activiteiten met een geldig `wp_id` tellen mee), dan verandert er niets: 409 en een mislukte run met reden `veiligheidsgrens`. Precies de helft mag.
- Een tweede lezing tijdens een lopende lezing geeft 409.
- Een activiteit met een ongeldige vorm telt als ongeldig en de rest gaat door. Een ongeldige vorm van het geheel, een ongeldige keuzelijst of te veel activiteiten geeft 422.
- Een body boven 2 MiB (2097152 bytes) geeft 413.
- Het maximum is 2000 activiteiten per aanroep, 1000 keuzes per keuzelijst en 1000 categorieën of tags per activiteit; meer keuzes geeft 422, meer categorieën of tags maakt alleen die activiteit ongeldig (ADR-012, Grens van de lezing). De container schrijft de body als UTF-8 en meet hem vóór het versturen: boven 2 MiB meldt hij `site_onleesbaar` en stuurt hij niets. Bij 2000 activiteiten met de langste teksten (titel van 100, beschrijving van 2000 en link van 500 tekens) is de body groter dan 2 MiB; echte beschrijvingen zijn veel korter, en de bodygrens is de echte rem.

**Wat `taakrun` toont.** Elke lezing is een run met taak `lezen_wordpress`. Een geslaagde run heeft de aantallen `ontvangen`, `nieuw`, `bijgewerkt`, `gepubliceerd`, `verdwenen` en `ongeldig`. `bijgewerkt` telt alleen activiteiten waarvan iets veranderde of die weer op de site staan. Een mislukte run heeft een reden: `veiligheidsgrens`, of een van `site_onbereikbaar`, `site_geweigerd`, `site_onleesbaar` en `site_leeg` uit `lezen-mislukt`. `/status` toont de laatste lezing als **Laatste lezing site** en waarschuwt bij een mislukte lezing of een geslaagde lezing van meer dan 3 uur geleden (M4-08). Er komt geen logregel per activiteit.

**Rechten van de databaserol.** Migratie `0018_site_lezen` geeft `planner_api` per kolom wat de lezing nodig heeft: lezen, toevoegen en bijwerken van de kolommen van `activiteit` die de lezing zet (niet `commissie`, `soort`, `jaar` of `vaste_activiteit_id` bijwerken, en niet verwijderen), `keuze` vervangen (toevoegen en verwijderen, niet lezen) en `leesverzoek` lezen en verwijderen. De migratie maakt ook van het niveau een getal; zie [Bijwerken](bijwerken.md). De downgrade naar `0017` neemt de rechten, de kolommen en de tabellen terug en zet het niveau terug als tekst.

## Concepten klaarzetten (kant van de planner)

De container leest de opdrachten die een beheerder op **Klaar voor de site** klaarzet en maakt er concepten van in WordPress (ADR-012, Contract van de concepten, `app/api/openapi.yaml`). Beide routes vragen het recht `concepten:verwerken`.

| Aanroep | Wat de planner doet |
|---------|---------------------|
| `GET /api/v1/site/concepten` | Geeft hooguit 100 open opdrachten, de oudste eerst: `id`, `kenmerk` (16 tekens `0-9a-f`), `titel` (bij een cursus met `, les <n> van 4`), `niveau`, `beschrijving`, `start` en `eind` (`JJJJ-MM-DDTUU:MM`; een hele dag loopt van 00:00 tot 23:59), `hele_dag`, `categorieen`, `tags`, `locatie` en `organisator`. Een keuze die niet meer in de keuzelijst staat, ontbreekt |
| `POST /api/v1/site/concepten/<id>/resultaat` | `{"uitkomst": "gelukt", "wp_id": <getal>}` sluit de opdracht; `{"uitkomst": "mislukt" of "onzeker", "reden": <een van site_onbereikbaar, site_geweigerd, site_onleesbaar>}` ook. Een onbekende of al gesloten opdracht en een `id` boven 2^31 - 1 geven 404, een andere vorm 422. Hoort het `wp_id` al bij een andere opdracht of activiteit, dan sluit de planner de opdracht als `onzeker` met reden `site_onleesbaar`, bewaart ze het `wp_id` niet en antwoordt ze 200 |

De status van de activiteit blijft concept tot de lezing van de site de les of activiteit als gepubliceerd ziet (`wp_id` gelijk). De lezing zet dan de tijden van de opdracht gelijk aan die van de site; een cursus is op de site als alle vier de lessen gepubliceerd zijn. Een gepubliceerde les die van de site verdwijnt, geeft haar activiteit `van_site_weg_op`.

**Een proef met één activiteit.** Draai in `web` (de proef werkt ook met `CONCEPTEN_INGESCHAKELD=uit`): `docker compose exec web flask concepten proef <activiteit-id>`. Dat werkt alleen voor een activiteit met status klaar, zonder cursus of training, en alleen als er nog geen opdracht is. De opdracht staat daarna op **Klaar voor de site**; het log krijgt `concept.proef`.

**Rechten van de databaserollen.** Migratie `0020_opdrachten`: `planner_web` leest `opdracht`, voegt alleen `activiteit_id`, `les`, `kenmerk` en de datums en tijden toe en wijzigt alleen `uitkomst` en `reden` (om een opdracht te heropenen); het `wp_id` zet alleen `planner_api`. `planner_api` leest `opdracht` en `keuze` en werkt `uitkomst`, `reden`, `wp_id`, `gepubliceerd` en de datums en tijden bij; hij maakt geen opdrachten. `planner_taken` heeft geen recht. De downgrade naar `0019` verwijdert de tabel `opdracht` met alle kenmerken; de activiteiten houden hun status.
