# Terugblik Sentinel, review M2-01

**Datum:** 2026-12-24
**Taak:** review van de gestagede wijziging voor M2-01 (#27): Dependabot, `uv audit` in CI en `documentatie/beheer/bijwerken.md`.

## Wat ging goed

De opdracht noemde de toetspunten, de bronnen en de leidende bron. De proef op een kwetsbare lock was in een paar stappen te doen: een kopie van `pyproject.toml` en `uv.lock` met jinja2 3.1.4 gaf exitcode 1, het origineel exitcode 0. De suite draaide in één keer: 344 geslaagd, 0 mislukt, 0 overgeslagen.

## Wat kon beter

De opdracht vroeg naar vastgepinde versies buiten Dependabot, maar niet naar wat Dependabot zelf voorstelt. Dat bleek de grootste vondst: Dependabot stelt ook een nieuwe hoofdversie van een image voor (botenloodsbeheer #575: postgres 17 naar 19, #389: python 3.14 naar 3.15).

## Wat deed ik zelf goed

Ik heb de pull requests van Dependabot in botenloodsbeheer bekeken als bewijs van wat Dependabot echt doet, in plaats van op de documentatie van GitHub te vertrouwen. Zo is aangetoond dat `docker-compose` op `/` `compose.dev.yml` oppikt en dat hoofdversies langskomen.

## Wat heb ik onderweg verbeterd

De eerste auditproef draaide op een los minimaal project. Ik heb hem herhaald op een kopie van de echte `pyproject.toml` en `uv.lock`, zoals de opdracht vroeg.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Toets bij Dependabot ook welke pull requests het in botenloodsbeheer werkelijk opende (`gh pr list --author app/dependabot`), en of de beheerdocumentatie zegt wat je doet met een nieuwe hoofdversie."
