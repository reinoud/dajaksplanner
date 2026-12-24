# Terugblik aegis: statische securityanalyse milestone 1

**Datum:** 2026-12-24
**Taak:** statische securityanalyse van M1-01 tot en met M1-08 op `main`, rapport `werk/review/2026-12-24-aegis-milestone-1.md`, issues #27 en #28.

## Wat ging goed

De opdracht noemde de ADR's, de aandachtspunten en de omgeving: testdatabase, uv en het laden van `.env`. De fixture `als_rol` en `gemigreerde_db` uit `tests/conftest.py` maakten de rechtencontrole met één pytest-bestand mogelijk. Er was geen `psql` nodig. `uv audit` zit in uv 0.14, dus de controle van de afhankelijkheden kon zonder iets te installeren.

## Wat kon beter

`.env` bevat geen `TEST_DATABASE_URL`. De eerste run faalde daarop, en ik moest de vorm opzoeken in `documentatie/beheer/lokaal-starten.md`. De eerste `gh issue create` werd tegengehouden door een controle op "alembic upgrade" in de tekst van de issue. Na tien minuten zonder antwoord ging het commando niet door. Ik heb de tekst toen in bestanden gezet en de zin herschreven.

## Wat deed ik zelf goed

Ik heb elke bewering over toegang met een positieve controle getest. Ik bewees dat de inlog en `/gebruikers` werken voordat ik de geweigerde POST's telde, en ik toetste vijf toegestane handelingen naast zeventien verboden. Ik heb de vergelijking met botenloodsbeheer gebruikt om een gat te vinden dat in geen enkele story-diff zichtbaar was: Dependabot en de imagescan.

## Wat heb ik onderweg verbeterd

Mijn reproductie faalde eerst op TOTP-hergebruik: de inlog volgde in dezelfde tijdstap als het instellen. Ik heb de klok 30 seconden vooruit gezet. Daarna heb ik punten die al besloten zijn in een ADR (uitloggen, blokkade per account) als restpunt gemeld en niet als issue, om geen ruis toe te voegen.

## Wat kan structureel beter

- Zet in de opdracht: "TEST_DATABASE_URL staat niet in `.env`; gebruik `postgresql+psycopg://planner:${POSTGRES_PASSWORD}@127.0.0.1:5432/<eigen database>_test`."
- Zet in de opdracht: "Schrijf de tekst van een issue eerst met Write naar de scratchpad en geef hem mee met `--body-file`; een commando met woorden als 'alembic upgrade' wordt tegengehouden."
- Zet in de briefingchecklist: "Vergelijk bij elke statische analyse per milestone `.github/` en `docker/` met botenloodsbeheer; wat daar al is ingericht en hier ontbreekt, valt tussen de stories in."
