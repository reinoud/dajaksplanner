# Terugblik Bedrock, M3-07 Dit jaar niet en toch plannen (#94)

Datum: 2026-12-28. Taak: bouw M3-07 in de worktree `dajaks_planner-94`, branch `feature/94-niet-dit-jaar`.

## Wat ging goed

- De opdracht verwees naar bestanden en gaf de besluiten van de regie vooraf (migratienummer, logacties, rollen, "vrij"). Daardoor was er geen bouwstop.
- Verwachte datums eerst met een script uit `app.planregels` gerekend (scratchpad `reken.py`, `reken2.py`), dus geen gokwerk in de tests.
- Hergebruik: `voorstellen` kreeg één kleine functie `vrij`, en `toch plannen` neemt het eerste voorstel uit dezelfde functie. Geen tweede regel.
- Acht mutanten, alle gedood door een eigen test (scratchpad `mutanten.py`).

## Wat kon beter

- De opdracht noemt een "lijst met mogelijkheden" alsof die bestaat. Die pagina bestond niet (alleen ADR-002 en ADR-015 noemen hem). Ik bouwde `/mogelijkheden`; dat is een ontwerpkeuze die vooraf had gemoeten.
- Besluit 7 ("foutmelding bij reden leeg") botst met ADR-016 ("reden mag leeg"). Ik volgde de ADR en meld het; de opdracht had dit moeten benoemen.
- Een eerste schets van de testbestanden bevatte slordigheden (`or True`, een lege `pass`). Pas bij het nalopen weggehaald; schrijf de test meteen af.
- `uv run ruff format` en `ruff check` draaiden pas aan het eind en gaven 49 meldingen op de nieuwe testbestanden (importeren van fixtures geeft F811).

## Wat deed je zelf goed

- De E2E-test controleert de datum na "toch plannen" tegen de database en niet tegen een vaste datum.
- Gevonden tijdens de E2E: een vakantie dichtbij de datum haalt W7 weg voor datums ervoor. De onhappy flow verwijdert daarom alle vakanties, niet alleen de verre.
- Een Kijker-POST krijgt 403, maar een GET op een POST-route geeft 405. De test doet daarom een POST met het CSRF-token.

## Wat heb je onderweg verbeterd

- `tests/test_taken.py`: de verwachte aantallen van de opschoning kregen `activiteiten`.
- Fixtures `wies`, `bram`, `kees`, `eigenaar` staan lokaal in het testbestand, zoals in de peerbestanden, in plaats van geïmporteerd met `noqa`.

## Wat kan structureel beter in de opdracht

Regels die de regie letterlijk kan overnemen:

- Zet in de opdracht: "Noem elke pagina of elk scherm dat in de story wordt genoemd en nog niet bestaat, met de keuze die de regie al maakt (naam, pad, rollen)."
- Zet in de opdracht: "Staat een besluit van de regie haaks op een ADR-zin, noem dan welke leidend is."
- Zet in de opdracht: "Draai `uv run ruff check` en `uv run ruff format --check` over `app tests migrations` na elk testbestand, niet pas aan het eind."
- Zet in de opdracht: "Een route die alleen POST kent, geeft voor een kijker met GET 405 en niet 403; test de rol met een POST met token."
- Zet in de opdracht: "In een datumtest met vakanties: een vakantie dichtbij een datum haalt W7 weg voor datums ervoor; wie W7 overal wil, verwijdert alle vakanties."
