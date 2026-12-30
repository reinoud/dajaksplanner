# Bijwerken

Pakketten, GitHub-actions en images staan vast op een versie of digest. Dependabot stelt wekelijks updates voor, pas als een versie 14 dagen oud is (`.github/dependabot.yml`). De testworkflow controleert `uv.lock` bij elk pull request met `uv audit --frozen` en faalt bij een bekende kwetsbaarheid.

| Wat | Waar | Wie stelt voor |
|-----|------|----------------|
| Python-pakketten | `uv.lock` | Dependabot, na het ophogen van `exclude-newer` |
| GitHub-actions | `.github/workflows/` | Dependabot |
| Images in `docker/Dockerfile`, `docker/Dockerfile.integratie`, `docker-compose.yml` en `compose.dev.yml` | digest in de `FROM`- en `image:`-regel | Dependabot; de twee Dockerfiles houden hetzelfde basisimage en dezelfde digest |
| Trivy in `docker/Dockerfile.trivy` | digest in de `FROM`-regel | Dependabot |
| Traefik in `tests/proxy/compose.proef.yml` | digest in `image:` | Dependabot; houd hem gelijk aan `compose.dev.yml`; voor de gedeelde Traefik zie [Proxyproeven](#proxyproeven) |
| Postgres-image in `.github/workflows/test.yml` | digest in `image:` | handmatig |
| OpenSSL-image in `tests/proxy/draai.sh` | digest in `openssl_image` | handmatig, Dependabot leest geen shellscript |
| uv in `.github/workflows/test.yml` | `pipx install uv==<versie>` | handmatig, gelijk aan de uv-stage in `docker/Dockerfile` |

## `exclude-newer` ophogen

`exclude-newer` in `pyproject.toml` is een vaste datum. Dependabot lockt binnen die grens, dus voor uv komt er pas een voorstel nadat de regie de datum ophoogt. Doe dat elke twee weken, of eerder bij een beveiligingsmelding:

1. Zet de datum op vandaag min 14 dagen.
2. Draai `uv lock --upgrade` en daarna `uv audit --frozen`.
3. Draai ruff en de tests, en open een pull request met `uv.lock` en `pyproject.toml`.

## Een melding van de wekelijkse audit

`.github/workflows/audit.yml` draait elke maandag `uv audit` op `uv.lock` (#59). Faalt hij, dan heeft een vastgepind pakket een bekende kwetsbaarheid en meldt GitHub dat aan wie de planning van de workflow het laatst wijzigde (volgens diens meldinginstellingen voor Actions). Na 60 dagen zonder activiteit in de repository zet GitHub de geplande run uit; zet hem dan weer aan onder Actions. Werk het pakket bij zoals hierboven, of wacht op het pull request van Dependabot als dat binnen de cooldown komt. Een melding over een lek in de planner zelf komt binnen via het tabblad Security (`SECURITY.md`).

De workflow heeft een tweede job, `imagescan` (#147). Die scant elke maandag, en op verzoek via **Run workflow**, de images `ghcr.io/reinoud/dajaks-planner-app:latest` en `ghcr.io/reinoud/dajaks-planner-integratie:latest` met hetzelfde Trivy-image, dezelfde opties en dezelfde waivercontrole als de scan bij een release (zie Imagescan en build-workflow). `latest` is de laatste stabiele release; een prerelease valt erbuiten. Faalt de job voor één van de twee, dan staat in het log welk pakket kritiek of hoog is, met de versie die het oplost.

- Werk eerst bij wat kwetsbaar is. Een pakket uit het basisimage (zoals OpenSSL of glibc) of Python zelf: hoog de digest van `python:3.14-slim` op in `docker/Dockerfile` en `docker/Dockerfile.integratie`, via het pull request van Dependabot of met de hand (zie [Een image-digest bijwerken](#een-image-digest-bijwerken)). Het basisimage staat vast op een digest, dus een nieuwe build zonder nieuwe digest geeft hetzelfde pakket. Alleen `libpq5` installeert de build zelf met `apt-get` en komt bij een nieuwe build vanzelf bij. Een pakket in `uv.lock` werk je bij zoals hierboven.
- Maak daarna een patchrelease (zoals `v0.4.1`); `images.yml` bouwt en scant het nieuwe image (zie [Imagescan en build-workflow](#imagescan-en-build-workflow)), en de volgende wekelijkse run toetst het ook.
- Werk de server bij volgens "De planner bijwerken op de server". Het draaiende image blijft kwetsbaar tot dat gebeurd is.
- Is er nog geen bruikbare oplossing, zet dan een waiver met einddatum in `.trivyignore` (zie Imagescan en build-workflow). Zonder oplossing meldt Trivy niets.

## Een pull request van Dependabot beoordelen

Lees de releasenotes in het pull request, let op een grote sprong in versie en op nieuwe afhankelijkheden. Wacht tot de testworkflow groen is. Een pull request voor de docker-ingangen verandert een digest of tag: bekijk de diff op die regels. Dependabot stelt ook een nieuwe hoofdversie voor, zoals Postgres 17 naar 18 of Python 3.14 naar 3.15. Merge die niet zonder plan: een nieuwe hoofdversie van Postgres start niet op het bestaande datavolume en vraagt een dump en terugzetten. Merge de rest met een gewone squash-merge.

## Een image-digest bijwerken

Dependabot past de digest aan in `docker/Dockerfile`, `docker/Dockerfile.integratie`, `docker-compose.yml` en `compose.dev.yml`, pas als de nieuwe digest 14 dagen oud is. Is het dringend, zoals na een melding van de wekelijkse imagescan, doe het dan zelf: `docker pull python:3.14-slim` en daarna `docker image inspect python:3.14-slim --format '{{index .RepoDigests 0}}'` geeft de nieuwe digest. Zet die in de `FROM`-regel van beide Dockerfiles; ze gebruiken dezelfde digest. Het Postgres-image in `test.yml` werk je zelf bij: kopieer de regel `image: postgres:...@sha256:...` uit `docker-compose.yml`. Werkt Dependabot de uv-stage in `docker/Dockerfile` bij, zet dan dezelfde versie in `pipx install uv==<versie>` in `test.yml`. Bouw daarna met `docker compose -f compose.dev.yml build` en start de stack om te controleren.

## De planner bijwerken op de server

1. Maak een back-up ([back-up en terugzetten](back-up.md)). Een migratie is niet altijd terug te draaien; de back-up is dan de weg terug.
2. Lees de releasenotes in `CHANGELOG.md`: een nieuwe release kan nieuwe variabelen in `.env` vragen of `docker-compose.yml` wijzigen. Haal `docker-compose.yml` en `.env.example` opnieuw op bij de tag (zie [installatie](installatie.md), stap 2) en vul nieuwe waarden aan in `.env`. De release met de API (M3-02) vraagt `DB_API_WACHTWOORD` en `API_PROXY_GEHEIM`; haal ook `docker/db-init.sh` opnieuw op en draai eerst `rollen.sh`, na `docker compose up -d --wait db` (zie [Databaserollen](installatie.md#databaserollen)), want de migratie stopt als `planner_api` ontbreekt. De gedeelde Traefik heeft dan het entrypoint `intern` (8081) nodig.
3. Zet de nieuwe versie in `.env` (`VERSIE=1.2.4`) en start:

   ```sh
   docker compose pull   # zelf bouwen: git checkout <tag> en docker compose build
   docker compose up -d
   ```

   `migrate` draait de databasemigraties vóór `web`, `api` en `worker` starten.
4. Controleer: `docker compose ps -a` (`migrate` op `Exited (0)`, de rest `healthy`), `curl -s https://planner.dajaks.nl/health/ready` en `/status` als beheerder. Controleer ook de databaseverbinding van `api`, want `healthy` zegt daar niets over (opdracht in [installatie, stap 5](installatie.md#stap-5-controleren)).
5. Controleer dat beide netwerken van de planner nog intern zijn. Compose neemt een bestaand netwerk over zoals het is en ziet een ontbrekende `internal: true` niet (#145):

   ```sh
   docker network inspect dajaks_planner_voorkant dajaks_planner_koppeling --format '{{.Name}} intern={{.Internal}}'
   ```

   Verwacht twee regels met `intern=true`. Zonder integratiecontainers bestaat alleen `voorkant`; de opdracht meldt dan `koppeling` als niet gevonden. Staat er `intern=false`, dan hebben `web` en `api` een weg naar buiten en heeft de host een adres binnen `KOPPELNET`, de standaardwhitelist van de robottokens. Herstel `voorkant` zoals in [installatie, stap 1](installatie.md#stap-1-het-netwerk-aanmaken) en `koppeling` zoals in [Integratiecontainers op de server](installatie.md#integratiecontainers-op-de-server). Wijkt `INSTALLATIE` af van `dajaks_planner`, gebruik dan die naam als voorvoegsel.

**Migratie 0018 (niveau als getal).** Het niveau van een activiteit en van een vaste activiteit wordt een getal van 0 tot en met 3. Tekst die precies 0, 1, 2 of 3 is, wordt dat getal. Andere tekst wordt 0 en komt als regel `Niveau: <oude tekst>` achter de beschrijving. Past die regel niet in 2000 tekens, dan stopt `migrate` met het aantal rijen en verandert er niets: kort de beschrijving of het niveau in via de planner en draai `docker compose up -d` opnieuw. Het aantal omgezette rijen staat in het log van `migrate` (`docker compose logs migrate`). De downgrade zet het getal terug als tekst; de regel in de beschrijving blijft staan.

Een herstart van Traefik is niet nodig: hij volgt de containers via de labels. Vraagt de release nieuwe labels of een andere Traefik-versie, draai dan eerst `tests/proxy/draai.sh` (zie [Proxyproeven](#proxyproeven)).

**Terug naar de vorige versie.** Zonder databasemigratie in de nieuwe release zet je de vorige `VERSIE` terug in `.env` en draait `docker compose up -d`. Met een migratie zet je de back-up van vóór de update terug op de vorige versie ([back-up en terugzetten](back-up.md)): de oudere versie start niet op een nieuwere database. Of de release een migratie heeft, staat in `CHANGELOG.md`.

## Proxyproeven

Na een wijziging aan de labels van `web` of `api` geldt alleen de versie in `tests/proxy/compose.proef.yml`: zet de gedeelde Traefik dan op die versie, of draai `tests/proxy/draai.sh` ook met de versie van de gedeelde Traefik. Voor dat laatste zet je tijdelijk de regel `image:` van `traefik` in `tests/proxy/compose.proef.yml` op de versie en digest van de gedeelde Traefik (op de server: `docker image inspect --format '{{index .RepoDigests 0}}' <image van Traefik>`; of uit de geschiedenis: `git log -p tests/proxy/compose.proef.yml`), draai je het script en zet je de regel terug, zonder te committen.

`tests/proxy/draai.sh` voert de proeven van ADR-013 uit die `web` en `api` raken, tegen een wegwerpstack met een losse Traefik op de versie van `tests/proxy/compose.proef.yml`: TLS 1.3 en de terugval, de doorverwijzing van 80, de koppen, de rem op inloggen (`/inloggen`, `/uitnodiging`, `/herstel`; GET nooit), de 404 op `/api/`, de 400 op een gecodeerd pad, de grens van 1 MB, `/health/*` zonder rem, het toegangslog zonder querystring of code, en dat Traefik zelf geen verzoek aan `web` of via de router van `api` logt. Voor `api`: een geldig token via `intern` (200), de 401 zonder of met een onbekend token, een vervalste `X-Planner-Proxy` of `X-Forwarded-For` zonder effect, de 404 op de publieke router en vanaf een ander netwerk dan `koppeling`, de 404 van `api:8000` zonder `X-Planner-Proxy` (met `/health/` bereikbaar), de 413 bij 2,1 MB (JSON) en 3,5 MB (Traefik), 20 keer 2,1 MB achter elkaar steeds 413 (nooit 502), de 429 bij 12 aanroepen in een seconde en geen tokenwaarde in de logs. Draai het vanuit de repository na elke wijziging aan de labels van `web` of `api`, aan het toegangslog of aan de Traefik-versie:

```sh
tests/proxy/draai.sh
```

Het script vraagt Docker, bouwt het image onder de eigen tag `dajaks-planner-proxytest`, gebruikt het compose-project `planner-proxy` en eigen netwerken, publiceert geen poorten en ruimt alles op. De dev-stack blijft ongemoeid. Het draait niet in de standaard `pytest`-run en niet in CI (duur en afhankelijk van Docker); een wijziging aan de labels hoort bij de review met de uitkomst van dit script. Sinds M3-03 bouwt het script ook het image `dajaks-planner-integratie-proxytest` en start het een nepbron (`tests/proxy/nepbron.py`) en `integratie-rijksoverheid`, met een volume voor het proeftoken en een extra netwerk `buiten`: de container roept de API via `intern` aan, draait zonder root en alleen-lezen, volgt geen omleiding en laat een nepgeheim uit zijn omgeving niet in zijn log, `taakrun` of de database komen. Het duurt een paar minuten (de bouw van het integratie-image komt erbij) en meldt per proef OK of FOUT.

## Imagescan en build-workflow

`.github/workflows/images.yml` draait bij elke gepubliceerde release (`published`). De workflow bouwt het image `ghcr.io/reinoud/dajaks-planner-app` uit `docker/Dockerfile` (alleen linux/amd64, zonder buildcache, zodat `apt-get` de nieuwste versie van `libpq5` haalt; het basisimage zelf staat vast op een digest), scant het met Trivy, en pusht het pas als de scan slaagt: `critical` of `high` met een oplossing stopt de workflow en er komt niets in ghcr.io. Dat is de imagescan vóór de uitrol. Van hetzelfde image maakt Trivy vóór de push een SBOM in CycloneDX JSON; na de push staat die als bijlage `dajaks-planner-app-<versie>.cdx.json` bij de release. Mislukt alleen de job `sbom`, draai hem dan opnieuw: het image staat al in ghcr.io. Dat geldt ook als één van de twee images faalt nadat het andere al is gepusht: GitHub slaat dan `sbom` over. Kies **Re-run failed jobs**; de job die al slaagde, pusht niet opnieuw en `sbom` draait daarna wel. Tag `v1.2.3` geeft de tags `1.2.3`, `1.2` en `latest`; een prerelease alleen zijn eigen tag.

- Het Trivy-image staat in `docker/Dockerfile.trivy`, zodat Dependabot het bijhoudt. De workflow leest de `FROM`-regel.
- De workflow bouwt twee images, elk met eigen scan, SBOM en push (matrix): `dajaks-planner-app` (`web`, `api`, `worker` en `migrate`) en `dajaks-planner-integratie` uit `docker/Dockerfile.integratie` (de integratiecontainers; `BRON` kiest de bron). Voor de uitrol van de integratiecontainers is het tweede image nodig (M3-11); de bijlagen `dajaks-planner-app-<versie>.cdx.json` en `dajaks-planner-integratie-<versie>.cdx.json` staan bij de release.
- Een kwetsbaarheid zonder oplossing stopt de release niet. Is er een oplossing die nog niet bruikbaar is, zet dan een waiver met einddatum in `.trivyignore` (`CVE-2026-12345 exp:2027-03-31`), met de reden in een issue met label `restrisico`. Na de einddatum telt de regel niet meer en stoppen de release en de wekelijkse scan weer.
- Lokaal scannen kan met hetzelfde commando als in de workflow, op een image dat je lokaal hebt:

  ```sh
  docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v "$PWD:/w:ro" -w /w \
    "$(awk '/^FROM/ {print $2}' docker/Dockerfile.trivy)" \
    image --ignore-unfixed --severity CRITICAL,HIGH --exit-code 1 <image>
  ```

- Een nieuwe hoofdversie van een basisimage (zoals Postgres 17 naar 18) merge je niet zonder plan; zie hierboven.
