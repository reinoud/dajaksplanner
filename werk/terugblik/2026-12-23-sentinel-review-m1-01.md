# Terugblik sentinel: review M1-01 projectskelet

**Datum:** 2026-12-23
**Taak:** review van de gestagede wijziging voor issue #3 (M1-01 Projectskelet, containers en health), branch `feature/3-skelet`

## Wat ging goed

De opdracht noemde de bronnen, de leidende ADR's en wat buiten de story valt. Daardoor ging de review over de acceptatiecriteria en niet over latere stories. De dev-stack draaide al, zodat criterium 1 en 2 live te controleren waren zonder iets op te bouwen. De suite was snel (29 tests in minder dan een seconde).

## Wat kon beter

De route uit het issue vraagt om `db` te stoppen en te zien dat `web` blijft draaien. Dat botst met "breek de dev-stack niet af". Ik heb die stap overgeslagen en vertrouw op de unittests met een onbereikbare database. Een losse projectnaam voor een tweede stack had de route volledig te toetsen gemaakt.

## Wat deed ik zelf goed

Ik controleerde dat het draaiende image dezelfde code bevat als de staging (hash over `app/*.py` en `migrations/env.py`), zodat de live controle echt over deze diff ging. Ik startte het image los zonder `SECRET_KEY` en met een te korte, en zag een melding van één regel zonder waarde. Ik controleerde de SHA van `actions/checkout` tegen de tag.

## Wat heb ik onderweg verbeterd

Ik zag dat `.env.example` een Fernet-sleutel laat maken met het image, terwijl elk compose-commando weigert zolang `.env` niet gevuld is. Dat heb ik met `docker compose --env-file /dev/null config` bevestigd in plaats van het alleen te vermoeden.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Als de route uit het issue een container moet stoppen, start de reviewer een tweede stack met `docker compose -p <naam>-review` en andere poorten, of zegt de opdracht dat die stap mag vervallen."
