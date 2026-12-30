# Terugblik foundation: ADR-012 v1.6.0

Datum: 2026-12-30. Taak: ADR-012 naar v1.6.0 (Concepten vastgesteld, grens van de lezing #180, aanvullingen uit M4-02 en M4-03), ontwerppunt keuzes in ADR-016 v1.18.0.

## Wat ging goed

De opdracht noemde per punt het bestand en de regels in de code. Daardoor was elk punt in één leesronde na te gaan. De meting in #180 gaf genoeg getallen om de grens te onderbouwen zonder nieuwe meting.

## Wat kon beter

Punt 3 ging uit van een jaargrens in `app/api/bronnen.py`. Die bestaat daar niet: de grens van 2000 tot en met 2100 geldt alleen voor `start` en `eind` van een activiteit in `app/api/site.py`, niet voor `van` en `tot` en niet voor vakanties en evenementen. Punt 5 noemde 404 en 429 los; in de code vallen ze onder "elke andere status dan 200" (`site_onleesbaar`).

## Wat deed ik zelf goed

Ik heb ook de container nagelopen (`integratie/__main__.py`) en gezien dat een 413 van de API nergens als mislukte lezing in `taakrun` landt. Daarom vraagt het besluit voor #180 dat de container de body zelf meet en `site_onleesbaar` meldt.

## Wat heb ik onderweg verbeterd

De onderbouwing van het getal noemde eerst alleen de gunstige kant van UTF-8. Ik heb de ergste meting (382 bij 2 bytes per teken) erbij gezet, zodat duidelijk is dat de bodygrens en niet het aantal de echte rem is bij lange teksten. De zin in Gevolgen over een mislukte P3 is vervangen door de uitkomst van M4-01.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Noem bij een grens uit de code alleen het bestand waar hij gebouwd is; vraag het agent na te gaan of hij ook elders geldt, en noem geen bestand waar hij mogelijk niet staat."
