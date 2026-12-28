# Terugblik Sentinel, review M3-07 (#94)

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor M3-07 "Dit jaar niet en toch plannen"

## Wat ging goed

De opdracht noemde de leidende bron, de overgenomen keuzes, de vragen en de mutanten die de regie wilde zien. De testdatabase, de E2E-fixture `live` en de fixtures `als_rol` en `alembic_config` werkten direct. De bouwer had per criterium een test met een duidelijke naam, zodat ik elke mutant aan een test kon koppelen.

## Wat kon beter

Vraag 6 (de navigatiebalk op 360 px) vroeg om een vergelijking met `main`. Daarvoor moest ik dezelfde E2E-proef in twee werkmappen draaien; dat kostte een eigen script met een variabele voor de werkmap. De tekst van de weigering ("om te te wijzigen") vond ik pas bij het lezen van de code, niet via een test: de tests zoeken alleen op "Kies eerst Toch plannen".

## Wat deed je zelf goed

Elke rechtenclaim staat op een query in `information_schema.column_privileges` en een echte UPDATE als `planner_taken`, ook na de downgrade. De mutanten draaiden via een import-hook die eist dat de oude tekst precies één keer voorkomt, zodat de worktree onaangeroerd bleef. De navigatiebalk mat ik met `scrollWidth` in plaats van alleen op het oog.

## Wat heb je onderweg verbeterd

Ik voegde mutanten toe naast de gevraagde: de controle in `_alleen_idee`, de controle bij klaar zetten, het statusfilter van de lijst, de weigering voor een eigen activiteit en `w6` in `vrij`. De laatste valt alleen op een test in `tests/test_voorstellen.py`; dat meld ik als observatie, niet als gat.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Vraagt een punt om een vergelijking met `main`, noem dan de werkmap van `main` en de variabele waarmee het script van de reviewer tussen werkmappen wisselt."
