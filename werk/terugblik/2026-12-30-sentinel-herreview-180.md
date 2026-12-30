# Terugblik Sentinel, herreview van het herstel van #180 en #187

Datum: 2026-12-30. Taak: herreview van het herstel (surrogaat in `codeer`, nieuwe `try`, vier lage punten) in de worktree van `fix/180-grens-lezing`.

## Wat ging goed

Beide diffs stonden klaar, dus het verschil was met één `diff` te zien. De opdracht noemde de mutant, de database en de te draaien tests, zodat er geen vragen overbleven. De gerichte suite draaide in anderhalve minuut: 556 geslaagd, 0 overgeslagen.

## Wat kon beter

Een mutant met alleen de oude `encode()` laat de tests ook falen, maar via de nieuwe `try` (melding `site_onleesbaar`) en niet via een gestopte container. Pas een tweede mutant met de hele gereviewde code liet de echte regressie zien. De opdracht had kunnen zeggen welke van de twee bedoeld was.

## Wat deed je zelf goed

Ik draaide twee mutanten in plaats van één, en controleerde in een tijdelijke test in de scratchpad dat de API een body uit `codeer` met `\ud800` in een naam aanneemt (200, die rij ongeldig, de rest door). Ik las de tekst van de CHANGELOG naast `_afdrukbaar` in `integratie/wordpress.py` en zag dat de zin niet klopt voor WordPress.

## Wat heb je onderweg zelf verbeterd

Na de eerste mutant zag ik dat die de nieuwe `try` meetestte. Ik voegde de tweede mutant toe, zodat vaststaat dat elke nieuwe test op de gereviewde code faalt (behalve de WordPress-test, die bestaand gedrag vastlegt).

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "De mutant is de gereviewde code zelf, niet alleen de teruggedraaide regel; draai een tweede mutant als het herstel ook een vangnet toevoegt."
- Zet in de opdracht: "Toets een zin in CHANGELOG of documentatie per bron of container waarop hij slaat, niet alleen tegen de gewijzigde functie."
