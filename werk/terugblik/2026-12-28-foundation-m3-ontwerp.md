# Terugblik foundation: ontwerppunten milestone 3

**Datum:** 2026-12-28
**Taak:** V5, V4, M3-04 en M3-07 vastleggen in de ADR's vóór de bouw van milestone 3

## Wat ging goed

De brief noemde per punt de bron, de ADR en de vraag die open stond. De besluiten in §7 van de backlog waren eenduidig, zodat V4 en V5 alleen uitwerking vroegen. Het lezen van `app/domein/ideeen.py` en `app/taken.py` liet zien wat al gebouwd is: `herreken`, `afhankelijk` en het sessieslot van de worker.

## Wat kon beter

M3-04 kwam bij de eerste telling op ruim 430 woorden, boven het budget van 350. De racetabel en de tabel met triggers moesten terug naar een alinea en een korte lijst. Een telling na het eerste blok had dat eerder laten zien.

## Wat deed ik zelf goed

Ik zag in de code dat dagelijks herrekenen in de worker een nieuwe race maakt: de taak kan een idee overschrijven dat een bewerker net met de hand wijzigde. Eén transactieslot op sleutel 2 dekt die race en de drie races uit #47 samen. Ook zag ik dat `planner_taken` geen `DELETE` op `activiteit` heeft; de taak verwijdert daarom geen idee, zodat de rechten niet veranderen.

## Wat heb ik onderweg verbeterd

M3-04 ingekort tot onder het budget. De afhankelijkheid in §4 van de backlog verwees nog naar het ontwerppunt; die is bijgewerkt. Het verband tussen M3-07 en `herreken` (een idee met dit jaar niet telt als beschermd) staat nu bij M3-07 in de backlog, omdat M3-04 en M3-07 los van elkaar gebouwd worden.

## Wat kan structureel beter

Zet in de opdracht: "Toets een nieuw gedrag van de worker op races met `web` en op de rechten van `planner_taken` in ADR-007, en noem de functies in `app/domein/` die het al doen." Zet ook in de opdracht: "Tel de woorden per ontwerppunt na het eerste blok, niet pas aan het eind."
