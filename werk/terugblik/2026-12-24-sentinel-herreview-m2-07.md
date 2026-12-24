# Terugblik: herreview van het herstel op M2-07 (#34)

**Datum:** 2026-12-24
**Taak:** herreview van `herstel-m207.diff` (overslaan bij vorm `datum`, ADR-016 v1.7.0), mutant en volledige suite.

## Wat ging goed

De diff was klein en de opdracht noemde precies wat getoetst moest worden. `lees` is de enige ingang voor opslaan (regel 344) en wijzigen (regel 363), dus één regel dekt beide paden. De mutant viel om op de nieuwe test, de suite gaf 1348 geslaagd, 0 mislukt, 0 overgeslagen.

## Wat kon beter

De nieuwe test heet `..._en_schuift_niet`, maar toetst alleen de opgeslagen vlag. Het niet schuiven zelf zit in `app/domein/ideeen.py:97` en een bestaande rekentest. Ook het wijzigen heeft geen eigen test; dat is aanvaardbaar omdat het dezelfde functie gebruikt.

## Wat deed ik zelf goed

Ik vervang in de mutant alleen `lees` en controleer met een assert dat het mutatiepunt bestaat, zodat een gewijzigde regel de mutant niet stil laat slagen.

## Wat heb ik onderweg verbeterd

Mijn eerste poging om het wachtwoord te lezen ging via `python-dotenv`; ik heb een terugval met een kort script in python3 gezet, zodat de stap niet afhangt van een pakket.

## Wat kan structureel beter

Zet in de opdracht: "Geef bij een herstel dat één functie raakt de exacte regels van het mutatiepunt mee, en noem welke bestaande test het gedrag eromheen al dekt."
