# M4-07 Proef: de container maakt concepten in de lokale WordPress

Datum: 2026-12-31. Issue #165. Opsteller: Bedrock. Bron: ADR-012 v1.6.2 (Concepten, Contract van de concepten), issue #165 (criteria 1 tot en met 3, daarbij 4).

## Uitkomst

Alle zeven controles slagen, ook bij een tweede run achter elkaar. Er blijven na afloop geen concepten met een `planner-`slug en geen applicatiewachtwoorden achter (gecontroleerd met wp-cli: 0 en 0).

Versies: WordPress 6.9.4, The Events Calendar 6.18.7.1 (de testopstelling in `testopstelling/wordpress/`). Account `planner-test` (Medewerker).

Herhalen: `testopstelling/wordpress/start.sh`, daarna `uv run python testopstelling/wordpress/proef_concepten.py`.

## Wat de proef doet

Het script draait de echte code van de container (`integratie.__main__.maak_concepten`) tegen de lokale WordPress. De planner is een nepserver in het script: de routes van M4-06 (`GET /site/concepten`, `POST /site/concepten/<id>/resultaat`) bestaan nog niet op main. Tussen container en WordPress staat een doorgeefserver die elk verzoek en elk antwoord opschrijft en bij proef C3 het antwoord op de `POST` laat verdwijnen. Het applicatiewachtwoord is een wegwerpwaarde: het staat in een tijdelijke map (mode 0700) die aan het eind verdwijnt, en niet in de uitvoer.

## Per controle

| Controle | Issue | Uitkomst |
|----------|-------|----------|
| C1 | Criterium 1 | Geslaagd. Antwoord `gelukt` met het `wp_id`; in de database status `draft`, `post_name` `planner-0123456789abcdef`, titel `🛶 🛶 Proefles &amp; uitleg`. Categorie, tag, locatie en organisator komen terug zoals verstuurd. WordPress kreeg precies `GET /wp-json/wp/v2/tribe_events` (200) en `POST /wp-json/tribe/events/v1/events` (201). |
| C2 | Criterium 2 | Geslaagd. De titel `Proefcursus, les 2 van 4` met niveau 1 staat als `🛶 Proefcursus, les 2 van 4`. |
| C3 | Criterium 3 | Geslaagd. WordPress maakte het concept (201), het antwoord kwam niet aan (time-out na 3 seconden): niets gemeld, 1 concept met die slug. De volgende ronde deed alleen `GET` (200), vond het concept en meldde `gelukt` met hetzelfde `wp_id`. Daarna nog 1 concept met die slug. |
| C4 | Criterium 4 | Geslaagd. Een locatie die niet bestaat (999999) geeft 400 van WordPress. Gemeld: `mislukt`, `site_onleesbaar`. De tweede opdracht van de lijst is niet aangeraakt en er is niets gemaakt. |
| C5 | Extra | Geslaagd. Een hele dag zonder keuzes (lege lijsten, geen locatie en organisator) wordt een concept met `all_day` waar. |
| C6 | Extra | Geslaagd. Een fout wachtwoord geeft 401 op het zoeken: niets gemeld, niets gemaakt. |
| log | Criterium 5 | Geslaagd. De log van de ronden (7 regels) bevat noch het wachtwoord noch de inlogkop. |

## Wat de proef niet toont

- De draaiende container (Docker-image, `/run/secrets`, alleen-lezen, geen root) tegen de echte API. Dat kan pas na de merge van M4-06, omdat `api` de twee routes dan pas kent. De proef is dan een uitbreiding van `tests/proxy/draai.sh`, of een handmatige run met de dev-stack.
- Een verbroken verbinding na het verzenden. Die loopt in de code langs dezelfde tak als de time-out (`Onbereikbaar` uit `verkeer.vraag`); de proef toont alleen de time-out.
- Gedrag op dajaks.nl (andere plugins, beperkte REST API): pas bij het proefconcept van M4-12, met akkoord van de stakeholder.
- Of een Medewerker op dajaks.nl dezelfde locaties en organisatoren mag koppelen als lokaal (zie het rapport van M4-01).

## F-punten (afwijking of gat, niet gebouwd, voor foundation of de stakeholder)

1. **Stap 1 vertrouwt het slugfilter.** (Besluit regie: gebouwd; één evenement met een andere slug is `onzeker`, `site_onleesbaar`; ADR-012 v1.6.3.) Oorspronkelijke bevinding: Eén evenement in het antwoord geldt als `gelukt`, ook als zijn slug een andere is dan `planner-<kenmerk>`. Het kernendpoint filtert op slug (P3), maar het slugfilter van The Events Calendar deed niets; een filter dat stilletjes niets doet, laat de container het verkeerde concept koppelen. Een controle op de slug in het antwoord (`_fields=id,slug`) vangt dat. Niet gebouwd: de tabel in ADR-012 vraagt er niet om.
2. **Stap 1 met een antwoord dat de tabel niet noemt.** Een 200 met een lijst van één evenement zonder bruikbaar `id`, of een 200 dat geen lijst of geen JSON is, valt onder "elk ander antwoord": niets melden, ronde stopt. Dat is gebouwd; het staat niet letterlijk in de tabel.
3. **Een 4xx bij stap 2 die opnieuw kan lukken.** De tabel zet elke 4xx (behalve 401 en 403) op `mislukt` met `site_onleesbaar`, dus ook 408 en 429. De opdracht is dan dicht tot een beheerder haar opnieuw opent. Gebouwd zoals de tabel; of 408 en 429 als "niets melden" horen, is een keuze voor foundation.
4. **Kano-tekens met spaties.** ADR-012 zegt "kano-tekens voor het niveau". Gebouwd: de tekens met een spatie ertussen en één spatie voor de titel (`🛶 🛶 Titel`), zoals de testopstelling en dajaks.nl ze tonen; het lezen accepteert beide vormen.
5. **Velden van het `POST` buiten P1.** De container stuurt ook `all_day` en `start_date` en `end_date` als `JJJJ-MM-DD UU:MM:00`, laat `venue` en `organizer` weg bij `null` en stuurt lege lijsten voor categorieën en tags. P1 bewees alleen de variant met alle keuzes; C5 toont de rest op 6.18.7.1.
6. **Twee extra eisen aan het wachtwoordbestand.** Het bestand moet één regel gewone ASCII-tekens zijn, anders slaat de container de ronde over met de melding `Het wachtwoordbestand is onbruikbaar`. ADR-012 zegt alleen "niet leeg". Reden: een tweede regel of een regeleinde breekt de inlogkop, en de fout van `http.client` bevat de kop. Ook stopt de container bij het starten als `WP_GEBRUIKER` een dubbele punt of stuurteken bevat.
7. **De lijst van de planner geeft geen 200.** De ADR noemt alleen een antwoord dat geen lijst is. Gebouwd: een andere status wordt gelogd (zoals bij het leesverzoek) en er volgt geen ronde.

## Restpunten

- De proef met de draaiende container en de echte API volgt na de merge van M4-06 (zie boven).
- Een test die `MAX_OPDRACHTEN` van API en container vergelijkt, komt pas als beide lijnen gemerged zijn (opdracht van de regie).
- `docker/geen-wachtwoord` is een leeg bestand in de repository, de standaard van `WP_WACHTWOORD_BESTAND`. Zonder dat bestand weigert `docker compose up` te starten als `secrets/wp_app_wachtwoord` ontbreekt (`bind source path does not exist`, nagespeeld in een eigen compose-project).
