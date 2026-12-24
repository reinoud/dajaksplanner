# Terugblik Sentinel, review M2-11 (#11)

**Datum:** 2026-12-24
**Taak:** review vóór commit van de gestagede diff op `feature/11-uitrol` (productie-compose, toegangslog, `ProxyFix`, 400 op een gecodeerd pad, images-workflow, beheerdocumentatie). Oordeel: akkoord, met drie punten in de documentatie die niet blokkeren.

## Wat ging goed

De opdracht noemde de fouttakken die getoetst moesten worden en de vorm van de mutanten. Daardoor kon ik de review afbakenen. De suite slaagde in één run: 1498 geslaagd, 0 mislukt, 0 overgeslagen. Ruff gaf geen meldingen. Van de veertien mutanten faalden er twaalf op een gerichte test. De twee die bleven staan, gedragen zich gelijk aan het origineel: `x_proto=1` is de standaard van Werkzeug, en zonder handler schrijft het toegangslog ook zonder de controle op `access_log_enabled` niets. Met `x_proto=0` faalde de test wel.

## Wat kon beter

Twee opdrachten bleven hangen op Blast Radius en zijn na tien minuten niet uitgevoerd: `alembic upgrade head` op een eigen wegwerpdatabase, en het wissen van mijn proefdump in de scratchpad. Daardoor heb ik back-up en terugzetten getoetst op een klein schema dat ik met psql heb gemaakt, zonder de echte migraties. De proefdump met verzonnen gegevens staat nog in `/private/tmp/claude-502/s/193493549490/scratchpad/sentinel-review-m2-11/back-up/planner-proef.dump`.

## Wat deed ik zelf goed

Ik heb de mutanten in een kopie met symlinks gedraaid. Alleen het gemuteerde bestand was een echte kopie, en de worktree bleef ongewijzigd. Een run zonder mutatie (M0) liet eerst zien dat de kopie werkt. Ik heb ook getest wat de documentatie belooft: `docker compose ps` op de dev-stack laat een gestopte `migrate` niet zien, en `db-init.sh` met mode 644, zoals na `curl`, wordt door de entrypoint van Postgres ingelezen en werkt.

## Wat heb ik onderweg verbeterd

Mijn eerste proef zette `db-init.sh` met een bind mount vanaf macOS in de container. Docker Desktop toont zo'n bestand als uitvoerbaar, en de proef faalde dan om een reden die op een Linux-server niet voorkomt. Daarna heb ik het bestand in de container gekopieerd met mode 644, zodat de proef aansluit op de server.

## Wat kan structureel beter

- Zet in de opdracht: "Een proef met een wegwerpdatabase (`docker run` van Postgres en `alembic upgrade head` op een eigen poort) is toegestaan; vraag dit vooraf aan bij de stakeholder als Blast Radius het tegenhoudt."
- Zet in de opdracht: "Toets elke `docker compose ps` in de documentatie op de dev-stack: een gestopte container verschijnt alleen met `-a`."
- Zet in de opdracht: "Een proef met een bind mount op macOS zegt niets over bestandsrechten op de Linux-server; kopieer het bestand in de container."
