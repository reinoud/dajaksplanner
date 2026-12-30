# Terugblik Sentinel, delta-review M4-04 (#162)

Datum: 2026-12-30. Taak: controle van het laatste herstel van M4-04.

## Wat ging goed
De twee diffs maakten het verschil klein en snel na te lopen.

## Wat kon beter
De opdracht noemde de testvariabele niet; `.env` bevat geen `DATABASE_URL`, dus mijn eerste poging faalde.

## Wat deed je zelf goed
Gedrag van `keuzes.js` en het formulier naast de tekst gelegd in plaats van alleen de tekst te lezen.

## Wat heb je onderweg zelf verbeterd
De URL opgebouwd volgens `documentatie/beheer/lokaal-starten.md` regel 81.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: `export TEST_DATABASE_URL="postgresql+psycopg://postgres:${DB_SUPERUSER_WACHTWOORD}@127.0.0.1:5432/<naam>_test"`.
