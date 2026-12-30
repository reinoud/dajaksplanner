# Terugblik sentinel, review #118 (venster vakanties)

Datum: 2026-12-30. Taak: review vóór commit van het venster per schooljaar bij `PUT /api/v1/bronnen/vakanties`, met de volledige suite.

## Wat ging goed
De diff was klein en de opdracht noemde besluit, bestanden, testdatabase en de vorm van een mutant. De suite draaide in één keer: 2191 geslaagd, 0 gefaald, 0 overgeslagen. Negen mutanten op de regel met het venster vielen elk op de verwachte grenstest. De API-proef van bedrock stond in zijn terugblik, dus die hoefde niet opnieuw.

## Wat kon beter
De harness zette lange opdrachten na drie minuten op de achtergrond, ook de suite. Wachten met korte `sleep`-stappen kostte extra rondes. `ruff format --check .` stond niet in de opdracht en niet in de checklist; ik vond de afwijking pas door zelf de CI-workflow te lezen.

## Wat deed je zelf goed
De mutant vervangt alleen `bronnen._vakantie` via een plugin die de functie uit de kopie haalt; zo laadt de kopie geen tweede set routes op de blueprint. Ik zocht naar een randgeval in de nieuwe code en vond `schooljaar` `0000-0001`: vóór de wijziging 200, nu 500 (`date(0, 7, 1)`), met dezelfde reproductie aangetoond tegen de functie zonder venster.

## Wat heb je onderweg verbeterd
Na een extra fout in de mutantrun (`test_een_time_out_geeft_site_onbereikbaar`) heb ik die test los opnieuw gedraaid: geslaagd, dus een tijdgevoelige test onder belasting en geen gevolg van de mutant.

## Wat kan structureel beter in de opdracht of de afspraken
Zet in de opdracht: "Draai vóór de review `uv run ruff check .` en `uv run ruff format --check .`, zoals de job `test` in `.github/workflows/test.yml`; een formaatfout is niet akkoord, want de check moet groen zijn."
Zet in de opdracht: "Een nieuwe rekenstap op een gevalideerde invoer (zoals `date(jaar, …)`) krijgt een test op de uiterste waarde die de validatie doorlaat."
