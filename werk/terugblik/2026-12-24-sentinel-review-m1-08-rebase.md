# Terugblik Sentinel, review van de rebase van M1-08

Datum: 2026-12-24. Taak: de conflictoplossing toetsen na de rebase van M1-08 (`feature/10-log-en-status`, commit `1cf306a`) op `main` met M1-05.

## Wat ging goed

De range-diff maakte de toets klein: alleen de hunks die de rebase veranderde, naast elkaar met de oude versie. Met `git diff origin/main | grep '^-'` was in één keer te zien welke regels van `main` verdwijnen; elke verdwenen regel bleek bedoeld door M1-08 of vervangen door een betere. De suite gaf hetzelfde als bij de regie: 240 geslaagd, 0 mislukt, 0 overgeslagen, ruff schoon.

## Wat kon beter

De opdracht noemde de documenten waarin conflicten zaten, en daar klopte alles. De verouderde zin stond in een bestand zonder conflict: `documentatie/beheer/log-en-status.md` is nieuw in M1-08 en had dus geen conflict, maar verwijst wel naar M1-05 als iets dat nog moet komen. Een zoekactie op de storycodes over de hele werkmap vond hem pas.

## Wat deed ik zelf goed

Ik heb de migratie heen en terug zelf geprobeerd met een tijdelijke test in de scratchpad (`head`, `0005`, `head`, `base`, `head`), omdat de test in `tests/test_beheer.py` alleen omlaag gaat. Ik heb gecontroleerd dat de browsertests in de 240 zitten, zodat de link Accounts in de nieuwe `nav` echt is aangeklikt.

## Wat heb ik onderweg verbeterd

De eerste poging om de scratchtest met de fixtures van het project te draaien faalde op het importpad. Met `PYTHONPATH=.:tests` en `-p conftest` werkte het, zonder iets in de testmap te zetten.

## Wat kan structureel beter

Zet in de opdracht: "Zoek na een rebase in de hele werkmap naar de storycode van de net gemergde story (`grep -rn 'M1-0X'`), ook in bestanden zonder conflict. Een tekst met 'volgt met' of 'tot dan' over die story is verouderd."
