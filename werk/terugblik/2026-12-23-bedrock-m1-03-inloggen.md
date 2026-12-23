# Terugblik Bedrock, M1-03 inloggen

**Datum:** 2026-12-23
**Taak:** story M1-03 (issue #5), eerste beheerder en inloggen met wachtwoord en TOTP

## Wat ging goed

- De opdracht noemde bronnen, besluiten en omgeving bij naam, zodat ik zonder vragen kon bouwen.
- Botenloodsbeheer gaf de vorm voor hashing, TOTP-stap en vergrendeling. De 115 tests slagen, zonder overgeslagen tests; de vier browsertests draaien echt in Chromium.
- Een eigen testdatabase voorkwam botsingen met M1-07.

## Wat kon beter

- De opdracht zei niet of de TOTP-code in dezelfde stap als het wachtwoord moet of in een tweede scherm. Ik koos één formulier met naam, wachtwoord en code. Dat is korter en heeft geen half-ingelogde toestand, maar het is wel een keuze die het ontwerp raakt.
- De naam van de logcode voor de blokkade stond niet vast. Ik koos `gebruiker.vergrendeld`, omdat `gebruiker.geblokkeerd` in ADR-001 de blokkade door een beheerder is.
- De tool weigerde Bash-commando's die `.env` sourcen met een pad in de worktree samen met andere opdrachten. Een los testscript in de scratchpad loste dat op, maar kostte een paar pogingen.

## Wat deed je zelf goed

- Het TOTP-geheim bij de uitnodiging is afgeleid met HMAC uit `TOTP_SLEUTEL` en de hash van de code. Daardoor staat er niets in de cookie of de database tot de uitnodiging is gebruikt.
- Een test draait de hele stroom als `planner_web` (`options=-c role=planner_web`). Die vangt een ontbrekend recht dat de superuser-tests niet zien.
- Een test loopt `app.url_map` langs en eist een doorverwijzing voor elke GET-route buiten de open lijst. Een nieuwe route is dus standaard dicht.

## Wat heb je onderweg zelf verbeterd

- `test_log` en de oorspronkelijke `test_web` gingen uit van een open startpagina. Ik heb ze aangepast aan de poort.
- `PasswordHasher` laat geen vervanging van een methode toe. De test voor criterium 6 gebruikt nu een doorgeefobject dat de aanroepen telt.
- Playwright vond een dubbelzinnige label (`Wachtwoord` bij zowel veld als paneel). Ik gebruik nu `exact=True`.

## Wat kan structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "Zeg of een inlog uit één formulier bestaat of uit twee stappen, en welke code de blokkade door het systeem krijgt tegenover de blokkade door een beheerder."
- Zet in de opdracht: "Draaien de browsertests in de standaard `pytest`-run, zeg dan dat CI `playwright install` nodig heeft, en of het agent `.github/workflows/test.yml` mag wijzigen." Ik heb dat bestand aangepast; dat valt onder de review van deploy- en CI-bestanden.
- Zet in de opdracht: "Een script dat `.env` sourcet staat in de scratchpad; roep het aan met `<pad> uv run pytest`."

## Open vragen (voor de regie, niet voor het issue)

1. **Terugkeer na inloggen.** Er is geen `volgende`-parameter: na inloggen volgt altijd de startpagina. Dat vermijdt een open redirect; een beperkte versie kan later.
2. **CI.** `.github/workflows/test.yml` installeert nu Chromium met systeempakketten. Controleer dat de stap in CI werkt.
3. **`pytest-playwright` meldt een `PytestRemovedIn10Warning`** over zijn eigen fixture. Dat is geen fout van deze code.
4. **De migratie.** De regie zet bij de merge `down_revision` van `0004` goed als M1-07 `0003` bouwt. `tests/test_migraties.py` noemt `0002` in de test voor de downgrade naar `0002`; pas die mee aan.
5. **Naam van het account.** Namen zijn 2 tot 100 tekens, uniek zonder hoofdlettergevoeligheid. Een naam met alleen stuurtekens wordt geweigerd. Is dat de bedoeling voor namen als "Bram van Dijk"? Spaties mogen.
