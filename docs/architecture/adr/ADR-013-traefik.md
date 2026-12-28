# ADR-013 Traefik

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.6.0
**Bron:** afgeleid van botenloodsbeheer ADR-013 v1.7.3; besluiten van de stakeholder van 2026-12-23

## Context

Op de server draait één gedeelde Traefik voor meer diensten van de vereniging, waaronder botenloodsbeheer. Hij vindt containers via de Docker-provider en labels. De planner komt op `planner.dajaks.nl`, met `INSTALLATIE=dajaks_planner`. De compose bevat geen eigen Traefik, behalve lokaal in `compose.dev.yml`.

## Besluit

**Netwerken.** Op het gedeelde netwerk van Traefik zou elke dienst `api:8000` rechtstreeks kunnen aanroepen. Traefik sluit daarom aan op twee netwerken van deze installatie, die de beheerder eenmalig aanmaakt met `docker network create --internal` en aan het netwerkbestand van de server toevoegt.

| Netwerk | Leden | Eigenschap |
|---------|-------|-----------|
| `dajaks_planner_voorkant` | Traefik, web, api | intern, extern aangemaakt |
| `dajaks_planner_koppeling` | Traefik (alias `traefik`), integratie-wordpress, integratie-rijksoverheid, integratie-uitdordrecht | intern, extern aangemaakt, subnet `KOPPELNET` (standaard `10.207.0.0/24`) |
| `achterkant` | web, api, worker, migrate, db | intern, uit de compose |
| `buiten` | de drie integratiecontainers | uitgaand; elke container roept alleen zijn eigen `BRON_URL` aan (ADR-017) |

Op de server is op 2026-12-23 vastgesteld dat `10.207.0.0/24` vrij is.

**Controles.** Middlewares en routers staan als labels op `web` en `api`. Elke router noemt zijn entrypoint.

| Controle | Plek | Proef |
|----------|------|-------|
| TLS 1.3 en certificaat | `websecure`, `tls.certresolver=${TRAEFIK_CERTRESOLVER}`, `tls.options=modern@file` | `openssl s_client -tls1_2` faalt; `-tls1_3` slaagt |
| Doorverwijzing van 80 | Router op `web` met `redirectscheme` | `curl -I http://DOMEIN/` geeft 301 of 308 |
| CSP met `script-src 'self'`, `nosniff`, Referrer-Policy, Permissions-Policy, HSTS, geen serverkop | Middleware `headers` op `web`; op `api` alleen `nosniff` | Koppen aanwezig op `/`, een 404 en een 429 |
| Rem op inloggen: 30 per minuut per IP, burst 20, alleen POST | Router `Method(POST) && (PathPrefix(/inloggen) \|\| PathPrefix(/uitnodiging) \|\| PathPrefix(/herstel))`. `/herstel` bestaat nu niet (een herstellink is een `/uitnodiging/<code>`); rem en masker dekken het pad vooraf, zodat een latere herstelroute er niet buiten valt (#60) | Vanaf de 21e POST 429; GET nooit; getoetst op `/inloggen` en `/uitnodiging/<code>` |
| Rem API: 60 per minuut per token, burst 10; 300 per minuut per IP, burst 20 | Twee middlewares `ratelimit` op de router naar `api`; de token-rem kiest op de kop `Authorization` | 12 aanroepen in een seconde: 429 met `Retry-After` |
| Grootte | Applicatie 2 MB op `api` als JSON-413; Traefik `buffering` 3 MB op `api`, 1 MB op `web` | 2,1 MB: 413 als JSON; 3,5 MB: 413 van Traefik |
| Publieke router kent `/api/` niet | Regel van `web`: `Host(DOMEIN) && !PathPrefix(/api/)` | `https://DOMEIN/api/v1/ik` geeft 404 |
| Intern entrypoint | `intern` op 8081, niet gepubliceerd; router `ClientIP(KOPPELNET) && PathPrefix(/api/v1/)` | Vanaf `koppeling` 200; vanaf een ander netwerk 404 |
| Alleen Traefik bereikt `api` | Middleware `proxykop` zet `X-Planner-Proxy=${API_PROXY_GEHEIM}`; `api` vergelijkt met `hmac.compare_digest` en geeft anders 404, behalve op `/health/` | `http://api:8000/api/v1/ik` vanaf `web` geeft 404 |
| Geen vervalst clientadres | Geen `forwardedHeaders.trustedIPs` | Met `X-Forwarded-For` toont het log het eigen adres |
| Toegangslog zonder querystring en codes | Gunicorn met eigen logklasse, `/uitnodiging/` en `/herstel/` gemaskeerd; `accesslogs=false` per router | Code en querystring staan nergens |
| Gecodeerd pad | Applicatie: `abort(400)` als het pad een `%` of `//` bevat; de querystring telt niet | `/%2Finloggen` en `//inloggen` geven 400 |
| Health zonder rem | `/health/*` via de router van `web` | 100 keer zonder 429 |

**TLS-optie.** Alle routers op `websecure` verwijzen naar `modern@file`. Die optie moet in de file provider van de gedeelde Traefik bestaan; een verwijzing naar een ontbrekende optie sluit elke verbinding op de host. Ze moet ook gelijk zijn aan de optie `default`. Een browser kan een HTTP/2-verbinding naar een andere dajaks-site op dezelfde server hergebruiken voor de planner. Verschillen de TLS-opties van beide hosts, dan antwoordt Traefik met 421. Op 2026-12-23 is vastgesteld dat `modern@file` bestaat en gelijk is aan `default`.

**Eisen aan de gedeelde Traefik.** Docker-provider met `exposedByDefault=false`; entrypoints `web` (80), `websecure` (443) en `intern` (8081, niet gepubliceerd); geen `forwardedHeaders.trustedIPs` of `insecure`; `http.aliasHeadersStrategy=delete`; aangesloten op beide netwerken; een certresolver bij Let's Encrypt; dashboard en API van Traefik niet open, want die tonen de waarde van `proxykop`.

**Versie.** De proeven draaien op de Traefik-versie in `tests/proxy/compose.proef.yml`. De gedeelde Traefik draait een versie waarmee de proeven geslaagd zijn. Na een wijziging aan de labels van `web` geldt alleen de versie van de proef, of de proeven slagen opnieuw met de versie van de server; `tests/proxy/` herhaalt ze met één commando.

**Lokaal.** `compose.dev.yml` heeft een eigen Traefik op 127.0.0.1:8080 zonder TLS, met de constraint `traefik.docker.network=${INSTALLATIE}_voorkant`, zodat hij geen andere stack ziet.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| `web` en `api` op het gedeelde netwerk | Andere diensten bereiken `api` buiten Traefik om |
| Rem per token in Flask | Teller per Gunicorn-worker of een extra Redis |
| Een eigen TLS-optie voor de planner | Geeft 421 bij hergebruik van een verbinding tussen dajaks-sites |
| `compose.api-extern.yml` | De API is alleen voor de integratiecontainers; niemand van buiten heeft hem nodig |

## Gevolgen

- Een 429 van Traefik is platte tekst met `Retry-After`; de integratiecontainers lezen alleen de status.
- De gedeelde Traefik leest de Docker-socket en heeft daarmee de rechten van root op de host. Een socketproxy met leesrechten wordt aangeraden.
- Een ongezonde of startende `web` geeft 404 van Traefik zolang hij start.
- Wie de omgeving of labels van `api` kan lezen, kent het proxygeheim; dat is root op de host.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Subnet en `modern@file` vastgesteld (2026-12-23), open vragen vervallen; containers van ADR-017 op `koppeling` en `buiten` |
| v1.2.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.3.0 | 2026-12-24 | Gecodeerd pad: ook `//` geeft 400, zodat de rem niet afhangt van de padnormalisatie van Traefik (review #11) |
| v1.4.0 | 2026-12-28 | `/herstel` bestaat niet; rem en masker dekken het pad vooraf (#60) |
| v1.5.0 | 2026-12-28 | Versie van de proeven los van de gedeelde Traefik: proef op v3.8.1, server op v3.7.20 (Dependabot #41, #65; opdracht stakeholder) |
| v1.6.0 | 2026-12-28 | Burst per IP voor de API vastgelegd op 20: zonder burst (standaard 1) remt het IP-adres eerst en haalt de token-rem de burst van 10 nooit; keuze van de bouwer bij M3-02 (#90), ter bevestiging door de stakeholder |
