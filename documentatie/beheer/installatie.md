# Installatie en beheer

Deze handleiding is voor wie de planner op een server installeert. De planner draait in docker-compose achter een gedeelde Traefik, naast andere applicaties op dezelfde server (ADR-013). Die Traefik draait in een eigen stack; de compose van de planner levert alleen labels.

Andere delen: [back-up en terugzetten](back-up.md), [bijwerken](bijwerken.md), [log en status](log-en-status.md) en [lokaal starten](lokaal-starten.md).

## Opbouw

| Dienst | Taak | Netwerken |
|--------|------|-----------|
| `web` | de webinterface | `achterkant`, `voorkant` |
| `api` | de API voor de integratiecontainers (ADR-005), alleen via het entrypoint `intern` van Traefik | `achterkant`, `voorkant` |
| `worker` | achtergrondtaken, zoals de opschoning | `achterkant` |
| `migrate` | databasemigraties bij het starten | `achterkant` |
| `db` | PostgreSQL 17 | `achterkant` |
| `integratie-rijksoverheid`, `integratie-uitdordrecht`, `integratie-wordpress` | lezen de schoolvakanties, de evenementen van Uit Dordrecht en die van dajaks.nl en geven ze door aan `api`; alleen met het profiel `integratie` | `koppeling`, `buiten` |

`achterkant` maakt compose zelf, als intern netwerk. `voorkant` maakt de beheerder vooraf, zodat de gedeelde Traefik het kan opnemen. Op `voorkant` staan alleen Traefik, `web` en `api`. Een andere dienst op de server bereikt `web` en `api` dus niet buiten Traefik om.

`api` draait mee, maar niemand roept hem aan zolang de integratiecontainers ontbreken. `docker-compose.yml` bevat `integratie-rijksoverheid`, `integratie-uitdordrecht` en `integratie-wordpress` onder het profiel `integratie`, dus ze starten niet vanzelf. Het netwerk `koppeling`, het entrypoint `intern` en de tokens staan in [Integratiecontainers op de server](#integratiecontainers-op-de-server); de containers zelf in [Integratiecontainers](integratiecontainers.md). De planner werkt zonder ze.

`api` is niet bereikbaar op `https://planner.dajaks.nl/api/...`: de publieke router kent `/api/` niet (404 van Traefik). Hij antwoordt alleen op het entrypoint `intern`, voor aanroepen vanaf het netwerk `koppeling`, en alleen als Traefik de kop `X-Planner-Proxy` zet. Een aanroep rechtstreeks naar `api:8000` krijgt 404; alleen `/health/live` en `/health/ready` antwoorden.

## Eisen aan de gedeelde Traefik

De labels zijn getest met `traefik:v3.8.1` en `traefik:v3.7.20`; de gedeelde Traefik mag op een van beide staan. Na een wijziging aan de labels van `web` geldt de regel onder [Proxyproeven](bijwerken.md#proxyproeven). Een andere versie vraagt dat `tests/proxy/draai.sh` opnieuw slaagt (zie [bijwerken](bijwerken.md)). De Traefik moet:

- de Docker-provider gebruiken met `exposedByDefault=false`;
- de entrypoints `web` (80) en `websecure` (443) hebben, met precies die namen, en een entrypoint `intern` (8081) voor de API. Publiceer poort 8081 niet op de host. Heeft Traefik `intern` niet, dan kent hij de router van `api` niet: `web` werkt, de API blijft onbereikbaar;
- op die entrypoints geen `forwardedHeaders.trustedIPs` of `forwardedHeaders.insecure` zetten, zodat hij een binnenkomende `X-Forwarded-For` niet vertrouwt;
- op alle drie `http.aliasHeadersStrategy=delete` zetten (`--entrypoints.<naam>.http.aliasheadersstrategy=delete`), zodat een kop als `X_Forwarded_For` niet ongewijzigd doorgaat;
- aangesloten zijn op `<INSTALLATIE>_voorkant` en, voor de integratiecontainers, op `<INSTALLATIE>_koppeling` met de alias `traefik` (zie [Integratiecontainers op de server](#integratiecontainers-op-de-server));
- de TLS-optie `modern` hebben, in de file provider (`--providers.file.filename=...` of `--providers.file.directory=...`), zoals in `documentatie/beheer/voorbeelden/traefik/tls.yml`: alleen TLS 1.3 met de curves `X25519MLKEM768`, `X25519`, `CurveP256` en `CurveP384`. Traefik kan een TLS-optie niet met labels definiëren, dus de routers van de planner verwijzen ernaar met `tls.options=modern@file`. Bestaat de optie niet, dan sluit Traefik elke verbinding op die routers. De optie moet gelijk zijn aan de optie `default`, anders geeft Traefik een 421 als een browser een verbinding met een andere dajaks-site hergebruikt. Op de gedeelde Traefik bestaat `modern@file` en is hij gelijk aan `default` (vastgesteld op 2026-12-23);
- een certresolver hebben die het certificaat van `DOMEIN` bij Let's Encrypt aanvraagt. De naam komt in `TRAEFIK_CERTRESOLVER`;
- zijn dashboard en API niet openstellen: in de labels van `api` staat het geheim `API_PROXY_GEHEIM`.

Traefik leest de Docker-socket. Wie die socket leest, heeft de rechten van root op de host. Laat Traefik daarom via een socketproxy lezen die alleen leesrechten op containers geeft. Ook met alleen leesrechten zijn via `inspect` alle omgevingsvariabelen van de containers leesbaar, dus ook de geheimen in `.env`. Geef de socketproxy daarom alleen aan Traefik.

De toegangslog van Traefik mag aan staan: de routers van de planner zetten hem voor zichzelf uit. Een verzoek dat bij geen enkele router past, zoals `https://planner.dajaks.nl/api/...`, schrijft Traefik wel in zijn log. Dat geldt ook zolang `web` start of gestopt is: dan heeft `web` geen router en komen alle paden, ook codes en zoektermen, in de log van de gedeelde Traefik. Een ongezonde of startende `web` geeft 404 van Traefik.

## Stap 1: het netwerk aanmaken

Kies een naam voor de installatie (`INSTALLATIE`, voor de planner `dajaks_planner`) en maak het netwerk eenmalig aan. Het is intern:

```sh
docker network create --internal dajaks_planner_voorkant
docker network inspect dajaks_planner_voorkant --format '{{.Name}} intern={{.Internal}} subnet={{range .IPAM.Config}}{{.Subnet}}{{end}}'
```

De tweede opdracht hoort `intern=true` te tonen. Maakt de server zijn netwerken centraal aan met een eigen compose-bestand, zet daar dan `internal: true` bij het netwerk. Een netwerk zonder die instelling geeft `web` en `api` een weg naar buiten. Een bestaand netwerk kun je niet omzetten: stop de planner (`docker compose down`), koppel Traefik los (`docker network disconnect`), verwijder het netwerk, maak het opnieuw aan en koppel Traefik weer aan.

Neem het op in de compose van Traefik (als extern netwerk) en start die opnieuw. Het netwerk `dajaks_planner_koppeling` maak je pas voor de integratiecontainers aan, in [Integratiecontainers op de server](#integratiecontainers-op-de-server).

## Stap 2: bestanden en instellingen

Er zijn twee manieren om aan het image te komen. Op de host staan in beide gevallen `docker-compose.yml`, `docker/db-init.sh`, het lege bestand `docker/geen-wachtwoord` en `.env`.

**Kant-en-klaar image.** Bij elke release zet GitHub Actions het image `ghcr.io/reinoud/dajaks-planner-app` in ghcr.io (alleen linux/amd64), gescand met Trivy vóór de push. Release `v1.2.3` geeft de tags `1.2.3`, `1.2` en `latest`. Haal de bestanden op bij de tag, hier `v1.2.3`:

```sh
t=v1.2.3
u=https://raw.githubusercontent.com/reinoud/dajaksplanner/$t
mkdir -p planner/docker && cd planner
curl -fsSL -o docker-compose.yml $u/docker-compose.yml
curl -fsSL -o compose.images.yml $u/documentatie/beheer/voorbeelden/compose.images.yml
curl -fsSL -o .env.example $u/.env.example
curl -fsSL -o docker/db-init.sh $u/docker/db-init.sh
touch docker/geen-wachtwoord   # leeg bestand: de standaard voor het wachtwoord van integratie-wordpress
export COMPOSE_FILE=docker-compose.yml:compose.images.yml
```

Met `COMPOSE_FILE` gebruikt elke `docker compose`-opdracht hieronder beide bestanden; zet hem ook in elke nieuwe shell, of tik de opties `-f docker-compose.yml -f compose.images.yml` zelf. Zet in `.env` de versie, bijvoorbeeld `VERSIE=1.2.3`. Een pakket in ghcr.io is bij de eerste publicatie privé: zet het in GitHub onder het pakket op openbaar, anders moet de server inloggen bij ghcr.io.

**Zelf bouwen.** Haal de repository op bij de tag en bouw op de host. Zet `VERSIE=1.2.3` in `.env`: het image krijgt die versie op de statuspagina.

```sh
git clone https://github.com/reinoud/dajaksplanner.git planner && cd planner
git checkout v1.2.3
```

Ontbreekt `docker/db-init.sh`, dan weigert `docker compose up` te starten met `bind source path does not exist`. Haal het bestand dan op en start opnieuw.

Maak daarna de instellingen:

```sh
cp .env.example .env && chmod 600 .env
```

Vul de waarden in de tabel in. Wachtwoorden en sleutels bevatten alleen letters en cijfers, want ze komen in een database-URL (`openssl rand -hex 32`, elk een eigen waarde). `.env.example` legt elke variabele uit.

| Variabele | Waarde op de server |
|-----------|---------------------|
| `APP_OMGEVING` | `productie` |
| `BASIS_URL` | `https://planner.dajaks.nl`; in productie verplicht met `https://` |
| `DOMEIN` | `planner.dajaks.nl`, de host uit `BASIS_URL`; anders start `web` niet |
| `INSTALLATIE` | `dajaks_planner`, de naam uit stap 1 |
| `TRAEFIK_CERTRESOLVER` | de naam van de certresolver in Traefik, zoals `letsencrypt`; verplicht |
| `WEBAUTHN_RP_ID` | leeg: de host uit `BASIS_URL`; passkeys hangen eraan |
| `SECRET_KEY` | ondertekent sessiecookies, minstens 32 tekens |
| `TOTP_SLEUTEL` | Fernet-sleutel voor de TOTP-geheimen, zie `.env.example` |
| `DB_SUPERUSER_WACHTWOORD`, `POSTGRES_PASSWORD`, `DB_WEB_WACHTWOORD`, `DB_TAKEN_WACHTWOORD`, `DB_API_WACHTWOORD` | de databaserollen, zie [Databaserollen](#databaserollen) |
| `API_PROXY_GEHEIM` | minstens 32 tekens (`openssl rand -hex 32`): Traefik zet het als kop `X-Planner-Proxy` en `api` antwoordt 404 zonder die kop. Wie de omgeving of de labels van `api` kan lezen, kent het. Wijzigen: nieuwe waarde in `.env` en `docker compose up -d api`; `api` en zijn labels volgen samen |
| `PROXY_HOPS` | `1`: het aantal vertrouwde proxy's vóór `web` en `api`, hier alleen Traefik; bepaalt het clientadres in het log, het schema (https) en het adres dat de whitelist van een robottoken toetst; `0` vertrouwt geen kop van een proxy, waarna geen token meer binnenkomt |
| `KOPPELNET` | Het subnet van het netwerk `koppeling` (standaard `10.207.0.0/24`, ADR-013): de standaardwhitelist van een robottoken. Een ongeldige waarde stopt `web`; `api` leest hem niet, alleen het label van zijn router. Zie [Robottokens](tokens.md) |
| `VERSIE` | de versie van de release, bijvoorbeeld `1.2.3` |
| `CONCEPTEN_INGESCHAKELD` | `uit` (standaard) of `aan`. Met `aan` mag een beheerder op **Klaar voor de site** opdrachten voor concepten maken; met `uit` is de knop weg en geeft de server 403. Zet het pas op `aan` als `integratie-wordpress` met een token met het recht `concepten:verwerken` draait |
| `OPSCHOON_TIJDSTIP`, `TZ`, `LOG_NIVEAU` | dagelijkse opschoning (standaard `04:00`), tijdzone (`Europe/Amsterdam`) en logniveau (`INFO`) |

Een verkeerde of ontbrekende waarde stopt het starten. Compose weigert bij een ontbrekende verplichte variabele, met de naam in de melding; `web` stopt bij een ongeldige waarde, met de naam van de variabele in `docker compose logs web`.

## Stap 3: starten

```sh
docker compose pull   # alleen met compose.images.yml; zelf bouwen: docker compose build
docker compose up -d
docker compose ps -a
```

Compose start `db`, voert de migraties uit met `migrate` en start dan `web` en `worker`. `migrate` hoort na afloop op `Exited (0)` te staan; de andere drie op `healthy`. Traefik stuurt pas verkeer naar `web` als zijn healthcheck slaagt. Tot dan geeft het domein 404.

## Stap 4: de eerste beheerder

Er is geen standaardwachtwoord. Maak de eerste beheerder met de naam van de persoon, bijvoorbeeld Bram:

```sh
docker compose exec web flask gebruiker uitnodigen Bram
```

De opdracht toont één link, 24 uur geldig en eenmalig te gebruiken. De database bewaart alleen de hash. Stuur de link alleen aan die persoon. Die opent hem op `https://planner.dajaks.nl` en kiest een passkey of een wachtwoord met een authenticator-app.

## Stap 5: controleren

Vervang `planner.dajaks.nl` door de waarde van `DOMEIN` als die anders is. De beheerder voert de proeven uit vanaf een host die `DOMEIN` bereikt.

| Proef | Opdracht | Verwacht |
|-------|----------|----------|
| Doorverwijzing van 80 | `curl -I http://planner.dajaks.nl/` | `301` of `308` met `Location: https://planner.dajaks.nl/` |
| Applicatie en koppen | `curl -sI https://planner.dajaks.nl/inloggen` | `200`, met `Content-Security-Policy` (`script-src 'self'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy` en `Strict-Transport-Security`, zonder `Server` |
| Koppen op een 404 | `curl -sI https://planner.dajaks.nl/bestaat-niet` | `404` met dezelfde koppen |
| Health | `curl -s https://planner.dajaks.nl/health/ready` | `{"status":"ok"}`; bij `niet gereed` ontbreekt een migratie of de database |
| De publieke kant kent `/api/` niet | `curl -i https://planner.dajaks.nl/api/v1/ik` | `404 page not found` van Traefik |
| Gecodeerd pad | `curl -s -o /dev/null -w '%{http_code}\n' --path-as-is 'https://planner.dajaks.nl/%2Finloggen'` | `400` |
| Rem op inloggen | `curl -s -o /dev/null -w '%{http_code}\n' -X POST -d '' 'https://planner.dajaks.nl/inloggen?[1-25]'` | Eerst `400` (geen CSRF-token), vanaf de 21e `429`; een GET op `/inloggen` blijft `200`. Wacht daarna een halve minuut voor je opnieuw probeert |
| Geen rem op health | `curl -s -o /dev/null -w '%{http_code}\n' 'https://planner.dajaks.nl/health/live?[1-100]'` | 100 keer `200` |
| TLS 1.3 | `openssl s_client -connect planner.dajaks.nl:443 -tls1_3 -groups X25519MLKEM768` | `Protocol: TLSv1.3` en `Negotiated TLS1.3 group: X25519MLKEM768` (OpenSSL 3.5 of hoger) |
| Terugval zonder ML-KEM | `openssl s_client -connect planner.dajaks.nl:443 -tls1_3 -groups X25519` | slaagt met X25519; een client zonder ML-KEM mag bewust verbinden |
| TLS 1.2 geweigerd | `openssl s_client -connect planner.dajaks.nl:443 -tls1_2` | faalt met `alert protocol version` |

Een client die alleen TLS 1.2 kent, zoals een oude browser, bereikt de planner niet meer. `tests/proxy/draai.sh` voert dezelfde proeven uit op een wegwerpstack (zie [bijwerken](bijwerken.md)).

Controleer ook het toegangslog van `web`: `docker compose logs web` toont per verzoek één regel zonder querystring, en na `/uitnodiging/` of `/herstel/` staat `...` in plaats van de code (zie [log en status](log-en-status.md)).

Open daarna `/status` als beheerder: de worker heeft een hartslag, de migratieversie klopt en er staan geen waarschuwingen.

`docker compose ps -a` toont `api` als `healthy`. Die healthcheck kijkt alleen of het proces antwoordt (`/health/live`, ADR-010), niet of `api` bij de database kan. Controleer dat apart:

```sh
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready').read().decode())"
```

Verwacht: `{"status":"ok"}`. Een fout met `HTTP Error 503` betekent dat `planner_api` niet bij de database kan, meestal omdat het wachtwoord in de database niet dat uit `.env` is: zie [Probleem: wachtwoord van een databaserol geweigerd](#probleem-wachtwoord-van-een-databaserol-geweigerd). De proeven op de API (de 404 op de publieke router, de 404 zonder `X-Planner-Proxy`, de 429 en de 413) staan in `tests/proxy/draai.sh`. De proef vanaf het echte netwerk `koppeling` staat in de volgende paragraaf.

## Integratiecontainers op de server

Dit hoort bij de installatie als de planner de schoolvakanties en de evenementen zelf leest. Het raakt de gedeelde Traefik, dus de eigenaar van die Traefik voert het uit, met de proeven van de andere applicaties direct na de herstart. De planner zelf werkt zonder deze paragraaf.

**1. Het netwerk `koppeling`.** Het subnet is `KOPPELNET` uit `.env` (standaard `10.207.0.0/24`, ADR-013). Controleer eerst dat het vrij is: `docker network ls -q | xargs docker network inspect --format '{{range .IPAM.Config}}{{.Subnet}} {{end}}'` mag het subnet niet noemen. Maak het netwerk intern aan, met het subnet uit `.env` of de standaard:

```sh
KOPPELNET=$(sed -n 's/^KOPPELNET=//p' .env)
docker network create --internal --subnet "${KOPPELNET:-10.207.0.0/24}" dajaks_planner_koppeling
docker network inspect dajaks_planner_koppeling --format '{{.Name}} intern={{.Internal}} subnet={{range .IPAM.Config}}{{.Subnet}}{{end}}'
```

Verwacht: `intern=true` en het subnet van `KOPPELNET`. Is `koppeling` niet intern, dan heeft de host een adres binnen `KOPPELNET`, de standaardwhitelist van de robottokens, en kan elk proces op de host de API bereiken vanaf een vertrouwd adres. Herstel dat zoals bij stap 1.

**2. De compose van Traefik.** Neem het netwerk op als extern netwerk, met de alias `traefik`. De integratiecontainers bereiken Traefik onder die naam (`API_URL` is `http://traefik:8081/api/v1`):

```yaml
services:
  traefik:
    networks:
      dajaks_planner_koppeling: {aliases: [traefik]}
networks:
  dajaks_planner_koppeling: {external: true}
```

**3. Het entrypoint `intern`.** Heeft Traefik het al (voor andere applicaties), controleer het dan; zo niet, voeg het toe:

- `--entrypoints.intern.address=:8081`;
- poort 8081 niet publiceren op de host;
- geen `forwardedHeaders.trustedIPs` en geen `forwardedHeaders.insecure` op `intern`;
- `--entrypoints.intern.http.aliasheadersstrategy=delete`.

Een andere applicatie op `intern` (zoals botenloodsbeheer) houdt zijn eigen router; die van de planner laat alleen `KOPPELNET` door.

**4. Herstart Traefik** en loop daarna de proeven van de andere applicaties na, en stap 5 van deze handleiding. Gaat er iets mis, dan zet je de vorige configuratie van Traefik terug en start je opnieuw.

**5. Het token en de containers.** Maak de twee tokens en zet ze in `secrets/`, zoals beschreven in [Integratiecontainers](integratiecontainers.md#het-token) en [Robottokens](tokens.md). De uitleg staat daar; hier alleen de volgorde: eerst `docker compose --profile integratie pull` (met `compose.images.yml`), dan `docker compose --profile integratie up -d integratie-rijksoverheid`. Voor `integratie-uitdordrecht` zie [de eerste lezing](integratiecontainers.md#de-eerste-lezing-van-uit-dordrecht): de dienst wacht na een start een week. `integratie-wordpress` (token `secrets/api_token_wordpress`, recht `site:importeren`) start pas als de stakeholder akkoord geeft op het lezen van dajaks.nl; zie [Site lezen](integratiecontainers.md#dajaksnl-lezen-integratie-wordpress).

**6. De proeven op `intern`.** De proef vraagt `GET /api/v1/ik` met het token van `integratie-rijksoverheid`, eerst vanaf `koppeling` en dan vanaf een ander netwerk. De container leest het token zelf uit het bestand in `secrets/`, zodat het niet in je shellgeschiedenis of in het procesoverzicht komt. Met `VERSIE` uit `.env`:

```sh
IMAGE=ghcr.io/reinoud/dajaks-planner-integratie:$(sed -n 's/^VERSIE=//p' .env)
PROEF='import sys, urllib.request, urllib.error
t = open("/run/secrets/api_token").read().strip()
v = urllib.request.Request(sys.argv[1], headers={"Authorization": "Bearer " + t})
try:
    print(urllib.request.urlopen(v, timeout=5).status)
except urllib.error.HTTPError as f:
    print(f.code)'
docker run --rm --network dajaks_planner_koppeling -v "$PWD/secrets/api_token_rijksoverheid:/run/secrets/api_token:ro" \
  --entrypoint python "$IMAGE" -I -c "$PROEF" http://traefik:8081/api/v1/ik
docker run --rm --network dajaks_planner_voorkant -v "$PWD/secrets/api_token_rijksoverheid:/run/secrets/api_token:ro" \
  --entrypoint python "$IMAGE" -I -c "$PROEF" http://<naam van de Traefik-container>:8081/api/v1/ik
curl -sS --max-time 5 http://127.0.0.1:8081/api/v1/ik
```

| Proef | Verwacht |
|-------|----------|
| Vanaf `koppeling` | `200` |
| Vanaf `voorkant` (een ander netwerk) | `404`: de router laat alleen `KOPPELNET` door |
| `curl` op poort 8081 van de host | geen verbinding (`Connection refused`), want `intern` is niet gepubliceerd |
| `https://planner.dajaks.nl/api/v1/ik` | `404 page not found` van Traefik (stap 5) |

`tests/proxy/draai.sh` voert dezelfde proeven uit op een wegwerpstack, maar met een eigen Traefik; de proef hierboven toetst die van de server.

## Databaserollen

De webapplicatie, de worker en de API gebruiken elk een eigen databaserol met alleen de rechten die ze nodig hebben (ADR-005, ADR-006, ADR-007). `planner_web` mag het log lezen en aanvullen, `planner_taken` mag het ook opschonen, `planner_api` mag alleen tokens lezen, `laatst_gebruikt_op` bijwerken en weigeringen in het log zetten ([Robottokens](tokens.md)). De eigenaar `planner` is een gewone rol, geen superuser, en wordt alleen door `migrate` gebruikt. De superuser `postgres` is alleen voor `docker/db-init.sh`; alleen de dienst `db` krijgt zijn wachtwoord.

- Zet in `.env` `DB_SUPERUSER_WACHTWOORD`, `POSTGRES_PASSWORD` (de eigenaar `planner`), `DB_WEB_WACHTWOORD`, `DB_TAKEN_WACHTWOORD` en `DB_API_WACHTWOORD`, elk een eigen waarde met `openssl rand -hex 32` (alleen letters en cijfers).
- Bij een lege database maakt `docker/db-init.sh` de rollen. Heeft de server al een database, maak dan na het bijwerken van `.env` en `docker/db-init.sh` eerst `db` opnieuw aan, zodat de container de nieuwe waarden kent, en draai daarna het script: `docker compose up -d --wait db` en `docker compose exec db sh /docker-entrypoint-initdb.d/rollen.sh`. Zonder de eerste opdracht stopt het script, omdat een nieuw wachtwoord zoals `DB_API_WACHTWOORD` in de container ontbreekt. De gegevens in het volume blijven bewaard. Het script maakt ontbrekende rollen aan, zet de wachtwoorden opnieuw en maakt `planner` eigenaar van de database. Een bestaand volume waarin `planner` de superuser is, kun je niet omzetten: PostgreSQL staat niet toe dat de rol waarmee het volume is gemaakt zijn superuserrecht verliest. Maak dan een nieuw volume en zet de gegevens over met `pg_dump` (zie [back-up en terugzetten](back-up.md)).
- Draai de rollen vóór de migratie. De migratie zet de rechten en stopt als een rol ontbreekt; voor `planner_api` met de melding dat `docker/db-init.sh` eerst moet draaien. Bij een bestaande installatie die `api` toevoegt: zet `DB_API_WACHTWOORD` en `API_PROXY_GEHEIM` in `.env`, draai `rollen.sh` (hierboven), en start dan pas de nieuwe versie.

### Probleem: wachtwoord van een databaserol geweigerd

In de log van `db` staat bijvoorbeeld `FATAL:  password authentication failed for user "planner_taken"`. De rol bestaat, maar het wachtwoord in de database is niet het wachtwoord in `.env`. `docker/db-init.sh` zet de wachtwoorden alleen bij de eerste start met een lege database. Een gewijzigd wachtwoord of een volume van een eerdere installatie geeft deze fout. `planner_taken` hoort bij `worker`, `planner_web` bij `web`, `planner_api` bij `api` en `planner` bij `migrate`.

Staat er ook `has no password assigned`, dan heeft het script nooit gedraaid op deze database. Controleer met `docker compose exec db ls -l /docker-entrypoint-initdb.d/` dat `rollen.sh` een bestand is en geen map (een regel die met `d` begint). Is het een map, stop dan de stack, verwijder `docker/db-init.sh` op de host, haal het bestand opnieuw op en start opnieuw.

Zet daarna de wachtwoorden uit `.env` in de database:

```sh
docker compose up -d db
docker compose exec db sh /docker-entrypoint-initdb.d/rollen.sh
docker compose restart worker web api
```

De eerste regel maakt `db` opnieuw aan als `.env` is gewijzigd: het script leest de wachtwoorden uit de omgeving van de container en die staat vast vanaf het moment dat de container is gemaakt. De gegevens in het volume blijven bewaard. Blijft de fout, controleer dan of het wachtwoord alleen letters en cijfers bevat: een teken als `@`, `/`, `:` of `%` breekt de database-URL.

## Inloggen en geheimen

Inloggen kan met een passkey of met wachtwoord en TOTP (ADR-001). Eén instelling bepaalt waaraan passkeys hangen, twee bestaande doen ook iets:

- `WEBAUTHN_RP_ID` is het domein waaraan passkeys hangen. Leeg betekent de host uit `BASIS_URL` (`planner.dajaks.nl`). Een andere waarde moet die host zijn of een domein daarboven, anders stopt de start met een melding. Wijzigen, of een andere domeinnaam voor de planner, maakt alle bestaande passkeys onbruikbaar: iedereen moet dan een nieuwe passkey toevoegen, of een herstellink krijgen als dat de enige methode was. Een passkey werkt alleen op https (of op `localhost`).
- `SECRET_KEY` ondertekent de sessiecookie. Wijzigen beëindigt alle sessies.
- `TOTP_SLEUTEL` versleutelt de TOTP-geheimen en bepaalt het geheim in een open uitnodiging. Kwijt of gewijzigd: niemand kan dan nog inloggen met wachtwoord en TOTP, en iedereen moet een herstellink krijgen. Herstel eerst een beheerder met de opdracht hieronder; die herstelt daarna de andere accounts op het scherm Accounts. Bewaar `.env` daarom ook buiten de server (zie [back-up en terugzetten](back-up.md)).

De cookie is `Secure` zodra `BASIS_URL` met `https://` begint. Inlogpogingen beperkt Traefik per IP-adres (30 per minuut, burst 20, alleen POST op `/inloggen`, `/uitnodiging` en `/herstel`); de applicatie blokkeert een account 15 minuten na vijf mislukte pogingen. Alleen geslaagde inlogs en blokkades staan in het technische log.

### Een beheerder herstellen vanaf de server

Kan geen beheerder meer inloggen, dan herstelt iemand met servertoegang een beheerdersaccount:

```sh
docker compose exec web flask gebruiker herstellen Bram
```

De opdracht wist het wachtwoord, het TOTP-geheim en de passkeys van dat account, beëindigt zijn sessies en toont één link, 24 uur geldig en eenmalig, die werkt als een uitnodiging. De opdracht weigert een onbekende naam en een geblokkeerd account. Een beheerder heft een blokkade op het scherm Accounts op; is er geen beheerder meer die dat kan, maak dan met `flask gebruiker uitnodigen <nieuwe naam>` een nieuwe beheerder aan. De opdracht staat in het technische log als `gebruiker.hersteld` met de actor `cli`.

Accounts beheren gaat verder op het scherm Accounts (`/gebruikers`), alleen voor beheerders: uitnodigen, rol wijzigen, blokkeren, deblokkeren, verwijderen en herstellen. Elke handeling komt in het technische log. Een beheerder kan zijn eigen account niet blokkeren, verwijderen of herstellen, en de laatste actieve beheerder blijft altijd bestaan. Een handeling vraagt een inlog van maximaal 10 minuten oud.
