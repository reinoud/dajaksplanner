# Terugblik Sentinel, review #79

**Datum:** 2026-12-26
**Taak:** review vóór commit van de huisstijlwijziging (#79): eigen CSS van de planner naar `planner.css`, Dajaks-aanvulling gelijk aan het designsystem, basis 2.0.0.

## Wat ging goed

De opdracht noemde per punt wat te toetsen was en waar de bron stond. Elk punt was met een script te controleren: `cmp` voor de aanvulling, een diff met voorvoegselvervanging voor de verplaatste regels, SHA-256 per bestand voor het manifest.

## Wat kon beter

De opdracht zei "de CSP van de app (zie base.html en de beveiligingskoppen)". De CSP staat niet in de app maar in de Traefik-labels van `docker-compose.yml` en `compose.dev.yml`. Dat kostte een extra zoekronde.

## Wat deed ik zelf goed

Ik heb de verplaatsing en de hernoeming mechanisch vergeleken in plaats van op het oog: de verwijderde regels met `.dj-` vervangen door `.pl-` tegen `planner.css`, en een word-diff over templates en tests om te zien dat alleen klassenamen veranderen.

## Wat heb ik onderweg verbeterd

Een eerste vergelijking met `sed` gaf ruis, omdat de BSD-`sed` op macOS geen `\|` in een patroon kent. Ik ben overgestapt op `git diff --word-diff`, dat het antwoord direct gaf.

## Wat kan structureel beter

Zet in de opdracht: "De CSP staat in de Traefik-labels van `docker-compose.yml` en `compose.dev.yml`, niet in de app."
