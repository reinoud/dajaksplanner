# Terugblik Sentinel: herreview Dependabot Traefik v3.8.1 en Trivy 0.77.0

**Datum:** 2026-12-28
**Taak:** herreview van de gestagede diff op `chore/dependabot-traefik-trivy`, na een eerste review die alleen op documentatie niet akkoord was.
**Oordeel:** niet akkoord, op twee punten in documentatie.

## Wat ging goed

De opdracht noemde precies wat al getoetst was (versies, digests, Trivy, de proefrun) en wat niet meetelde (het oude draaiboek, `werk/terugblik/`). Daardoor bleef de review klein: twee patches lezen en één grep over de hele repository. De vier plekken uit de eerste review zijn hersteld en spreken elkaar niet meer tegen.

## Wat kon beter

De oude regel stond ook in de bron zelf: ADR-013 r47 ("De proeven draaien op dezelfde Traefik-versie als de gedeelde Traefik"). Die viel buiten de herstelronde, omdat de eerste review en het herstel bij de handleidingen bleven. Een ADR is leidend boven `documentatie/`, dus het herstel had daar moeten beginnen.

## Wat deed ik zelf goed

Ik zocht niet alleen op de drie opgegeven zoektermen in de diff, maar over de hele repository, en las daarna de vindplaatsen in hun context. Zo kwam de ADR boven. Bij vraag 2 heb ik `tests/proxy/draai.sh` nagelezen op een manier om een andere versie te kiezen; die is er niet, en dat maakt de nieuwe regel half uitvoerbaar.

## Wat heb ik onderweg verbeterd

Ik wilde eerst een variabele in `compose.proef.yml` voorstellen voor de Traefik-versie. Dat heb ik laten vallen: Dependabot leest een `image:` met interpolatie niet betrouwbaar, en één zin in de handleiding lost het ook op.

## Wat kan structureel beter

Zet in de opdracht: "Raakt de wijziging een regel uit een ADR, zoek dan eerst in `docs/architecture/adr/` en herstel de ADR met een regel in het wijzigingslog; de handleidingen volgen de ADR."

Zet in de opdracht: "Schrijf je een handeling voor de beheerder, noem dan ook hoe die handeling gaat (welk bestand of commando), of verwijs naar de plek waar dat staat."
