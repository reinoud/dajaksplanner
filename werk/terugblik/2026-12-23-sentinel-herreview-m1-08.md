# Terugblik Sentinel, herreview herstel M1-08

Datum: 2026-12-23
Taak: herreview van de hersteldiff voor M1-08 (technisch log en statuspagina), punten L1 tot en met L4.

## Wat ging goed

De opdracht noemde per punt het gewenste gedrag, de hersteldiff als apart bestand en een kant-en-klaar suitescript. Daardoor kon ik de diff direct tegen vier criteria leggen en de suite in één aanroep draaien: 191 geslaagd, 0 mislukt, 0 overgeslagen, ruff schoon.

## Wat kon beter

De vraag of de test met `REVOKE` rechten achterlaat, ging uit van een database die tussen tests blijft bestaan. Het schema blijft niet bestaan: `lege_db` in `tests/conftest.py` maakt het schema per test opnieuw. De vraag was daardoor snel te beantwoorden, maar de aanname in de opdracht klopte niet.

## Wat deed ik zelf goed

Ik heb eerst gecontroleerd dat het herstel in de index staat en dat er geen ongestagede wijzigingen zijn, zodat de suite de gereviewde stand test. Ik heb in `app/config.py` nagekeken dat een ongeldige `TZ` ook `web` stopt, voordat ik de tekst in ADR-009 en `worker.md` akkoord gaf.

## Wat heb ik onderweg verbeterd

Ik heb afgezien van een mutatietest op een kopie van de worktree. De nieuwe asserties (exacte logregel, de grens van 6 cijfers met 30 negens) maken zichtbaar wat er zou breken, en een kopie had alleen tijd gekost.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Noem bij een vraag over testisolatie welke fixture de database of het schema per test opnieuw opbouwt, of zeg dat dat nog niet bekend is."
