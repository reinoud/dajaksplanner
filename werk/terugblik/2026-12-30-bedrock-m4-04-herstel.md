Datum: 2026-12-30
Taak: herstel na review van M4-04 (#162), vijf punten van Sentinel

## Wat ging goed

De opdracht noemde bestand en regel per punt en zei welke ADR voorging. Daardoor was er geen twijfel of de uitzondering voor alleen-keuzes weg moest (ADR-016 v1.8.0 en v1.10.0).

## Wat kon beter

De opdracht noemde de testdatabase maar niet de URL-vorm van `TEST_DATABASE_URL`. Ik moest die uit `documentatie/beheer/lokaal-starten.md` en de conftest afleiden.

## Wat deed je zelf goed

Ik zocht met grep naar elke plek die de uitzondering noemde (code, changelog, handleiding, tests) en haalde ook de nu ongebruikte constante `MAX_KEUZES` uit `app/domein/keuzes.py` weg.

## Wat heb je onderweg zelf verbeterd

De E2E-test voor punt 4 en 5 staat als extra stap in de bestaande test, niet in een nieuwe, zodat er geen tweede browsersessie met accounts bijkomt.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "TEST_DATABASE_URL is `postgresql+psycopg://postgres:<DB_SUPERUSER_WACHTWOORD uit .env>@127.0.0.1:5432/<naam>_test`."
- Zet in de opdracht: "Een mutantcontrole draait in een kopie met een eigen testdatabase (`<naam>_mutant_test`), nooit op dezelfde database als de hoofdrun."
