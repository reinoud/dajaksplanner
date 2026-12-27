# Terugblik: review van #82, kalender als maandraster

**Datum:** 2026-12-26
**Agent:** Sentinel
**Taak:** review vóór commit van de staged diff van #82, met screenshots op 360 en 1280 px

## Wat ging goed

De opdracht noemde de omgeving, de testdatabase en de plek van de screenshots. Daardoor stond de render met testgegevens binnen een paar minuten. De opbouw per maand in `app/domein/kalender.py` is klein en klopt op de randen die ik naliep: eerste weekdag, jaargrens en regels over een maandgrens.

## Wat kon beter

De opdracht vroeg om contrast "tegen hun achtergrond". Dat liet open of de vlakken van het raster onder de 3:1 voor niet-tekstuele elementen vallen (WCAG 1.4.11), of dat de lijst eronder als tekstalternatief volstaat. Daardoor moest ik zelf kiezen welke drempel ik toets.

## Wat deed je zelf goed

Ik heb de dagen met meer markeringen bewust in de testgegevens gezet (vandaag, vakantie, feestdag en activiteit op één dag). Daardoor zag ik dat een activiteit de kleur van de vakantie wegdrukt. Het contrast heb ik met een script berekend, niet geschat.

## Wat heb je onderweg verbeterd

Naast de twee gevraagde screenshots heb ik uitsneden per maand gemaakt (december en maart), omdat een schermvullende opname de markeringen te klein toont om te beoordelen.

## Wat kan structureel beter

Zet in de opdracht: "Kleur in een raster of grafiek meet je tegen de achtergrond met drempel 3:1 (WCAG 1.4.11), ook als de lijst eronder dezelfde informatie als tekst geeft."

Zet in de opdracht aan de bouwer: "Leg vast welke markering wint als een dag meer soorten heeft, en laat elke soort een eigen vorm houden (rand, streep, stip), niet alleen een eigen achtergrondkleur."
