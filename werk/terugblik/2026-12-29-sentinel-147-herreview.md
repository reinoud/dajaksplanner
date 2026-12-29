# Terugblik Sentinel, herreview #147 (wekelijkse imagescan)

Datum: 2026-12-29
Taak: herreview van het herstel op de vijf punten van de eerste review van #147.

## Wat ging goed

Het herstel stond als losse diff klaar, naast de volledige gestagede diff. Daardoor kon ik elk punt direct naast de oude bevinding leggen. De vragen noemden de bestanden waaraan ik het herstel moest toetsen (de twee Dockerfiles en `dependabot.yml`), en de zoekopdracht had een duidelijke afbakening (welke mappen, en dat uitgebrachte paragrafen van `CHANGELOG.md` historisch zijn).

## Wat kon beter

De opdracht vroeg of de voorgeschreven weg een kwetsbaarheid in het basisimage oplost, maar niet of de doelparagraaf van de ankerlink die weg ook beschrijft. "Een image-digest bijwerken" noemt `docker/Dockerfile.integratie` niet en legt niet uit hoe je met de hand een nieuwe digest ophaalt. Dat vond ik zelf. Het is een kleine opmerking en geen bevinding in het herstel.

## Wat deed je zelf goed

Ik heb `actionlint` echt gedraaid op beide workflows (exit 0, geen meldingen) en de diff van `images.yml` nagelezen: alleen de commentaarregel is gewijzigd. Ook heb ik nagegaan dat de cooldown van 14 dagen in `dependabot.yml` ook voor de docker-ingang geldt, wat de weg via Dependabot vertraagt.

## Wat heb je onderweg zelf verbeterd

Mijn eerste zoekterm vond veel ruis ("nieuwste" in de gebruikersdocumentatie). Ik heb de treffers per bestand gelezen en `CHANGELOG.md` apart gezocht, zodat duidelijk bleef wat historisch is en wat niet.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: controleer bij een ankerlink niet alleen of het anker bestaat, maar ook of de doelparagraaf beschrijft waar de verwijzende zin naar verwijst.
