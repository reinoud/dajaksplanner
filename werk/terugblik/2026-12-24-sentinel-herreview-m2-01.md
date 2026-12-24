# Terugblik: herreview M2-01 (#27), bijwerken.md

Datum: 2026-12-24. Agent: Sentinel. Taak: herreview van de hersteldiff op `documentatie/beheer/bijwerken.md` na een eerder "niet akkoord". Oordeel: akkoord.

## Wat ging goed

De opdracht noemde de drie verwachte herstelpunten als gewenst gedrag, met de losse hersteldiff ernaast. Daardoor was de toets kort: per punt de regel in `bijwerken.md` lezen en naast `test.yml`, `compose.dev.yml` en `docker/Dockerfile` leggen. De melding dat de code al akkoord was en de suite niet opnieuw hoefde, scheelde een testrun.

## Wat kon beter

De opdracht zei niet of de datum van `exclude-newer` in `pyproject.toml` (2026-12-09, terwijl "vandaag min 14 dagen" 2026-12-10 geeft) binnen de toets viel. Die regel zit niet in de diff, dus ik heb hem niet als bevinding meegenomen.

## Wat deed ik zelf goed

Ik heb elke handeling in `bijwerken.md` tegen de repo gelegd, niet alleen de drie herstelde zinnen: de digest van Postgres is in `test.yml` en `compose.dev.yml` gelijk, de uv-versie in `test.yml` en de uv-stage in de Dockerfile is 0.14.0, en het buildcommando komt overeen met `lokaal-starten.md`.

## Wat heb ik onderweg verbeterd

Ik heb het werk beperkt tot drie leesopdrachten en de suite niet opnieuw gedraaid, omdat de hersteldiff geen code raakt.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: noem bij een herreview van documentatie welke bestanden buiten de diff wel of niet getoetst worden, zodat een afwijking buiten de diff niet als twijfelgeval blijft liggen.
