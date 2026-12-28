# Terugblik: herreview kleine bugs (#58, #38, #61, #62)

Datum: 2026-12-28. Taak: herreview van zes punten uit de eerste review, met twee mutanten op de uitleg bij een vergrendeld account.

## Wat ging goed

De zes punten waren concreet, met bestand en verwachting. Daardoor kon ik elk punt in één blik tegen de diff en de code leggen. De plugin met een `ChoiceLoader` wees de app in één keer naar het gemuteerde template.

## Wat kon beter

De opdracht noemt "wijs de app er via een plugin naar" zonder te zeggen waar `create_app` wordt opgehaald. `tests/conftest.py` importeert `create_app` zelf, dus de plugin moet die naam in `conftest` vervangen, niet in `app`.

## Wat deed ik zelf goed

Ik heb de bewering in de handleiding in de code nagelopen (`inloggen` en `_mislukt` in `app/domein/accounts.py`, de docstring en de controle in `app/domein/passkeys.py`) en niet alleen de tekst gelezen. Eerst een run zonder mutant, zodat een gedode mutant iets betekent.

## Wat heb ik onderweg verbeterd

Ik heb na het kopiëren van de templates met `diff` gecontroleerd dat elke mutant precies één regel verandert.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "De fixture `web` in `tests/conftest.py` gebruikt de naam `create_app` uit `conftest`; een plugin voor een gemuteerd template vervangt `conftest.create_app` in `pytest_configure`."
