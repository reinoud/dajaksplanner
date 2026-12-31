# ADR-009 Configuratie

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.11.0
**Bron:** afgeleid van botenloodsbeheer ADR-009 v1.6.0; besluiten van de stakeholder van 2026-12-23

## Context

De planner draait als één installatie op de server, naast andere diensten achter een gedeelde Traefik. Configuratie en geheimen komen uit de omgeving. De vuistregel: wat de installatie laat werken of geheim is, staat in de omgeving; wat een gebruiker in het dagelijks werk aanpast, staat in de database en geeft een logregel. Dat laatste zijn de vaste activiteiten, evenementen, vakanties, feestdagen en wekelijkse tochten (ADR-016).

## Besluit

| Variabele | Dienst | Standaard | Doel |
|-----------|--------|-----------|------|
| `SECRET_KEY` | web | geen, start niet zonder | Sessies (ADR-001) |
| `TOTP_SLEUTEL` | web | geen, start niet zonder | Versleuteling TOTP-geheimen |
| `DATABASE_URL` | web, api, worker, migrate | geen | Per dienst een eigen rol: `planner_web`, `planner_api`, `planner_taken`, eigenaar `planner` voor `migrate` |
| `DB_SUPERUSER_WACHTWOORD` | db | geen | Wachtwoord van de superuser `postgres`; alleen `docker/db-init.sh` gebruikt die rol. Geen applicatiedienst krijgt het |
| `POSTGRES_PASSWORD` | db, migrate | geen | Wachtwoord van de database-eigenaar `planner`, een gewone rol zonder SUPERUSER, CREATEROLE en CREATEDB; alleen `migrate` gebruikt die rol |
| `DB_WEB_WACHTWOORD` | db, web | geen | Wachtwoord van `planner_web` |
| `DB_TAKEN_WACHTWOORD` | db, worker | geen | Wachtwoord van `planner_taken` |
| `DB_API_WACHTWOORD` | db, api | geen | Wachtwoord van `planner_api` |
| `BASIS_URL` | web | geen | `https://planner.dajaks.nl` |
| `WEBAUTHN_RP_ID` | web | host uit `BASIS_URL` | Passkeys |
| `DIENST` | alle applicatiecontainers | `web` | `api` of `worker` laat `SECRET_KEY` en `TOTP_SLEUTEL` weg |
| `APP_OMGEVING` | alle | `productie` | `productie`, `ontwikkeling` of `test`; seed en debug alleen buiten productie |
| `API_PROXY_GEHEIM` | api | geen, start niet zonder | Minstens 32 tekens; Traefik zet het als kop `X-Planner-Proxy` (ADR-013) |
| `PROXY_HOPS` | web, api | 1 | Vertrouwd clientadres (ADR-005) |
| `KOPPELNET` | compose, web | `10.207.0.0/24` | Subnet van `koppeling` en standaardwhitelist van een robottoken |
| `CONCEPTEN_INGESCHAKELD` | web | `uit` | Knop voor concepten naar WordPress; pas `aan` na de proef (ADR-012). Het proefconcept via `flask concepten proef` werkt ook met `uit`; aanzetten vraagt geen nieuwe release (V6, V9) |
| `OPSCHOON_TIJDSTIP`, `TZ` | worker; alle | 04:00, `Europe/Amsterdam` | Achtergrondtaken (ADR-007) en de tijden in het technische log; `OPSCHOON_TIJDSTIP` is een tijd als `04:00`, `TZ` een tijdzone; een ongeldige waarde stopt worker en web bij het starten |
| `APP_VERSIE` | buildargument | `ontwikkeling` | Statuspagina |
| `VERSIE` | compose (`docker-compose.yml`) | geen; `ontwikkeling` bij zelf bouwen | De versie van de release: het buildargument `APP_VERSIE` en de tag van het image uit ghcr.io in `compose.images.yml` (M2-11) |
| `LOG_NIVEAU` | alle | `INFO` | Containerlog |
| `DOMEIN`, `INSTALLATIE`, `TRAEFIK_CERTRESOLVER` | compose, web | geen, `dajaks_planner`, geen | Labels en netwerknamen (ADR-013) |
| `BRON`, `BRON_URL` | integratiecontainers | geen | `wordpress` met `https://dajaks.nl`, `rijksoverheid` met `https://opendata.rijksoverheid.nl`, `uitdordrecht` met `https://uitdordrecht.com` (ADR-017) |
| `BRON_CATEGORIEEN` | integratie-uitdordrecht | `festival,braderie-en-jaarmarkt,dorpsfeest` | Slugs van de categorieën die gelezen worden, gescheiden door komma's |
| `BRON_TITELS` | integratie-uitdordrecht | `Big Rivers Festival` | Titels van evenementen die ook gelezen worden, gescheiden door puntkomma's, elk hooguit 100 tekens en zonder stuurtekens (anders stopt de container); leeg betekent niet zoeken |
| `WP_GEBRUIKER`, `WP_APP_WACHTWOORD_FILE` | integratie-wordpress | leeg, `/run/secrets/wp_app_wachtwoord` | Account voor concepten; leeg betekent alleen lezen. Zonder dubbele punt en zonder stuurtekens, anders stopt de container. De compose neemt `WP_GEBRUIKER` uit `.env`; het wachtwoordbestand is een niet-leeg bestand van één regel, dat de container elke ronde opnieuw leest (M4-07) |
| `WP_WACHTWOORD_BESTAND` | compose (`docker-compose.yml`, `compose.dev.yml`) | `./docker/geen-wachtwoord` | Het bestand op de host dat als secret `wp_app_wachtwoord` in de container komt, bijvoorbeeld `./secrets/wp_app_wachtwoord`. De standaard is een leeg bestand in de repository: de container maakt dan geen concepten en de compose start ook zonder `secrets/wp_app_wachtwoord` (M4-07) |
| `API_URL`, `API_TOKEN_FILE` | integratiecontainers | `http://traefik:8081/api/v1`, `/run/secrets/api_token` | Aanroepen naar `api` |
| `LEES_INTERVAL` | integratiecontainers | 60 minuten; 1440 in de compose voor rijksoverheid; 10080 voor uitdordrecht, ook als minimum | Hoe vaak de container leest |

Vaste waarden in code, niet instelbaar: bewaartermijn 5 jaar, maximale tokenduur 3 jaar, waarschuwing 31 dagen vóór verlopen, de rechtenlijst, de horizon van 18 maanden en de veiligheidsgrens van de helft bij het lezen. Dat zijn besluiten of beveiligingsgrenzen. Wijzigen gaat via een release.

`config.py` leest de omgeving één keer bij het starten en stopt met een duidelijke melding als een verplichte waarde ontbreekt of ongeldig is. `.env.example` bevat elke variabele met uitleg, zonder geheimen. Geheimen komen uit `.env` (mode 0600) of uit Docker secrets; de applicatie leest ook `<NAAM>_FILE`. Het applicatiewachtwoord van WordPress staat alleen op de server, in `secrets/wp_app_wachtwoord`, en alleen `integratie-wordpress` krijgt het.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Alles in de omgeving | Een vakantie wijzigen zou servertoegang vragen |
| Geheimen in de database | Bootstrapprobleem en een groter lek bij een gelekte database |
| Schakelaar voor de API | De API bestaat alleen voor de integratiecontainers; zonder container wordt hij niet aangeroepen |

## Gevolgen

- Nieuw ten opzichte van botenloodsbeheer: `CONCEPTEN_INGESCHAKELD`, `BRON`, `BRON_URL`, `BRON_CATEGORIEEN`, `BRON_TITELS`, `WP_GEBRUIKER`, `WP_APP_WACHTWOORD_FILE` en `LEES_INTERVAL`. Vervallen: de variabelen van de ledenbron en `API_INGESCHAKELD`.
- De statuspagina toont de stand van `CONCEPTEN_INGESCHAKELD`, nooit de waarde van een geheim.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | `WP_URL` wordt `BRON_URL`; `BRON` en `BRON_CATEGORIE` voor de kalenderbronnen (ADR-017) |
| v1.2.0 | 2026-12-23 | `BRON_URL` voor Uit Dordrecht gevuld, `BRON_CATEGORIE` wordt `BRON_CATEGORIEEN`, uitdordrecht leest eens per week (besluiten 2026-12-23) |
| v1.3.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.4.0 | 2026-12-23 | `POSTGRES_PASSWORD`, `DB_WEB_WACHTWOORD` en `DB_TAKEN_WACHTWOORD` toegevoegd; `docker/db-init.sh` maakt de rollen (M1-02) |
| v1.5.0 | 2026-12-23 | `OPSCHOON_TIJDSTIP` als `HH:MM` en `TZ` gecontroleerd bij het starten van de worker; `.env.example` en `compose.dev.yml` nemen `OPSCHOON_TIJDSTIP` over (M1-07) |
| v1.5.1 | 2026-12-23 | `TZ` geldt ook voor de tijden in het technische log; een ongeldige waarde stopt ook web (M1-08) |
| v1.6.0 | 2026-12-24 | `DB_SUPERUSER_WACHTWOORD` toegevoegd: de superuser `postgres` is alleen voor `docker/db-init.sh`. `planner` is een gewone eigenaar zonder SUPERUSER, CREATEROLE en CREATEDB en eigenaar van de database; `POSTGRES_PASSWORD` blijft zijn wachtwoord (M2-02, #28) |
| v1.7.0 | 2026-12-24 | `VERSIE` toegevoegd voor de productie-compose; `TRAEFIK_CERTRESOLVER` is verplicht in `docker-compose.yml` (M2-11, #11) |
| v1.8.0 | 2026-12-28 | `API_PROXY_GEHEIM` en `DB_API_WACHTWOORD` staan in code, `.env.example`, `compose.dev.yml` en `docker-compose.yml`; `DIENST=api` is geldig; `PROXY_HOPS` geldt voor `web` en `api`; `API_PROXY_GEHEIM` wordt ook uit `<NAAM>_FILE` gelezen (M3-02, #90) |
| v1.9.0 | 2026-12-30 | `CONCEPTEN_INGESCHAKELD`: het proefconcept via de CLI werkt met de knop uit, en proefconcept en knop volgen na de release via de configuratie (besluiten stakeholder 2026-12-30, V6 en V9) |
| v1.10.0 | 2026-12-30 | `BRON_TITELS` voor `integratie-uitdordrecht`: titels gescheiden door puntkomma's, standaard `Big Rivers Festival`, leeg is niet zoeken, hooguit 100 tekens, stop bij stuurtekens (#175, besluit stakeholder 2026-12-30) |
| v1.11.0 | 2026-12-31 | `WP_GEBRUIKER` komt uit `.env`; `WP_WACHTWOORD_BESTAND` kiest het bestand voor het secret `wp_app_wachtwoord`, standaard een leeg bestand; `WP_GEBRUIKER` zonder dubbele punt of stuurteken (M4-07, #165) |
