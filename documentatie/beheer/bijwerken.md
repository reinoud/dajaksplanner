# Bijwerken

Pakketten, GitHub-actions en images staan vast op een versie of digest. Dependabot stelt wekelijks updates voor, pas als een versie 14 dagen oud is (`.github/dependabot.yml`). De testworkflow controleert `uv.lock` bij elk pull request met `uv audit --frozen` en faalt bij een bekende kwetsbaarheid.

| Wat | Waar | Wie stelt voor |
|-----|------|----------------|
| Python-pakketten | `uv.lock` | Dependabot, na het ophogen van `exclude-newer` |
| GitHub-actions | `.github/workflows/` | Dependabot |
| Images in `docker/Dockerfile` en `compose.dev.yml` | digest in de `FROM`- en `image:`-regel | Dependabot |
| Postgres-image in `.github/workflows/test.yml` | digest in `image:` | handmatig |
| uv in `.github/workflows/test.yml` | `pipx install uv==<versie>` | handmatig, gelijk aan de uv-stage in `docker/Dockerfile` |

## `exclude-newer` ophogen

`exclude-newer` in `pyproject.toml` is een vaste datum. Dependabot lockt binnen die grens, dus voor uv komt er pas een voorstel nadat de regie de datum ophoogt. Doe dat elke twee weken, of eerder bij een beveiligingsmelding:

1. Zet de datum op vandaag min 14 dagen.
2. Draai `uv lock --upgrade` en daarna `uv audit --frozen`.
3. Draai ruff en de tests, en open een pull request met `uv.lock` en `pyproject.toml`.

## Een pull request van Dependabot beoordelen

Lees de releasenotes in het pull request, let op een grote sprong in versie en op nieuwe afhankelijkheden. Wacht tot de testworkflow groen is. Een pull request voor de docker-ingangen verandert een digest of tag: bekijk de diff op die regels. Dependabot stelt ook een nieuwe hoofdversie voor, zoals Postgres 17 naar 18 of Python 3.14 naar 3.15. Merge die niet zonder plan: een nieuwe hoofdversie van Postgres start niet op het bestaande datavolume en vraagt een dump en terugzetten. Merge de rest met een gewone squash-merge.

## Een image-digest bijwerken

Dependabot past de digest aan in `docker/Dockerfile` en `compose.dev.yml`. Het Postgres-image in `test.yml` werk je zelf bij: kopieer de regel `image: postgres:...@sha256:...` uit `compose.dev.yml`. Werkt Dependabot de uv-stage in `docker/Dockerfile` bij, zet dan dezelfde versie in `pipx install uv==<versie>` in `test.yml`. Bouw daarna met `docker compose -f compose.dev.yml build` en start de stack om te controleren.

## Imagescan en build-workflow

Volgt met M2-11 (#11).
