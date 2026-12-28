# Terugblik Sentinel, review M3-02 (#90)

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor M3-02 "Container `api` achter het entrypoint `intern`": testdekking, rechten van `0014`, mutanten.

## Wat ging goed

De opdracht noemde de vragen, de mutanten die minstens moesten en het runcommando. De bouwer had per criterium een test met een exacte vergelijking (`== {"fout": "Unauthorized"}`, `[regel] = weigeringen(api)`), waardoor elke mutant op de eerste run sneuvelde. De fixture `api` draait echt als `planner_api`; dat was met één query (`SELECT current_user`) te bewijzen.

## Wat kon beter

Mijn eerste reeks migratiemutanten was ongeldig: in zsh splitst `$TM` niet in woorden, pytest vond het pad niet, en mijn script telde elke niet-nul exitcode als "gedood". Ook verving de plugin een submodule niet bij modules die hem al importeerden (`app.api` hield het echte `tokens`). Beide vond ik pas omdat de uitvoer leeg of onlogisch was.

## Wat deed je zelf goed

Na de eerste verdachte uitvoer het script laten onderscheiden tussen "gedood" (een test faalt), "overleeft" en "fout in proef", en alle betrokken mutanten opnieuw gedraaid. Elke claim over rechten staat met de query uit `information_schema` en de uitkomst vóór en na de downgrade.

## Wat heb je onderweg verbeterd

De mutantplugin vervangt nu ook verwijzingen naar de submodule in andere modules, en voert een mutant van `app/__init__.py` uit in de eigen naamruimte van het pakket. De plugin staat in de scratchpad en is herbruikbaar (`sentinel-m3-02/plug/mutant.py`, `mut.py`).

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een mutantscript telt een mutant alleen als gedood als de samenvatting van pytest `failed` noemt; een fout bij het laden of `no tests ran` is een fout in de proef en wordt opnieuw gedraaid."

Zet in de opdracht: "Na een rebase controleert de bouwer de randen van ingevoegde tests: geen regel van de vorige test, zoals `engine.dispose()`, schuift naar de nieuwe."
