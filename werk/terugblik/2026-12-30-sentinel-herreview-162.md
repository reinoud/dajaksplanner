# Terugblik Sentinel, herreview M4-04 (#162 en #48)

**Datum:** 2026-12-30
**Taak:** herreview van de gestagede diff op `feature/162-keuzes` na het herstel van vijf punten, met mutanten, de volledige suite en een analyse van de time-outtest in `tests/test_integratie.py`.

## Wat ging goed

De opdracht noemde de vijf punten, de leidende ADR en de omgeving. De volledige suite liep in twee stappen: 2535 geslaagd zonder E2E (7 min 23 s) en 32 geslaagd in `tests/e2e` (1 min 2 s), samen 2567 geslaagd, 0 mislukt, 0 overgeslagen. Elk van de vier gedragspunten had een mutant die precies de nieuwe of omgedraaide test liet falen.

## Wat kon beter

De opdracht gaf geen losse hersteldiff mee, terwijl de briefingchecklist dat vraagt. Ik vond de stand van vóór het herstel in de scratchpad van de vorige review (`sentinel-162/kopie`) en kon zo de hersteldiff zelf maken. Zonder die kopie had punt (c) alleen op de volledige diff gekund. De bouwer draaide `ruff format --check` niet na het herstel; één regel in `tests/test_waarschuwingen_route.py` is te lang.

## Wat deed je zelf goed

Voor de time-outtest bleef het niet bij twaalf losse runs. Een klein script in de scratchpad (`race.py`) toont dat de wekker van `integratie/verkeer.py` kan afgaan terwijl de tak `except OSError` al loopt. De TimeoutError vervangt dan de Onbereikbaar. Daarmee is het een fout in de code en geen test die alleen op tijd leunt.

## Wat heb je onderweg zelf verbeterd

De eerste volledige run met `-n auto` faalde direct, want pytest-xdist is niet geïnstalleerd. Ik splitste de run in de suite zonder E2E en `tests/e2e`, zodat de mutanten op hun eigen database tussendoor konden draaien zonder de E2E-run te belasten.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Bewaar vóór een herstel de gereviewde stand als commit of als kopie in de scratchpad, en geef de reviewer van de herreview de hersteldiff mee (`diff -ru <oude kopie> <nieuwe kopie>`)."

Zet in de opdracht: "De bouwer draait na elk herstel `uv run ruff format --check .` en noemt de uitkomst in zijn antwoord."
