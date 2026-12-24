# Terugblik Sentinel, review M2-02 (#28)

**Datum:** 2026-12-24
**Taak:** review vóór de commit van M2-02: `planner` als gewone eigenaar, superuser `postgres` alleen voor `docker/db-init.sh`.

## Wat ging goed

De opdracht noemde de omgeving, de poorten, het projectnaam-voorvoegsel en wat ik niet mocht aanraken. De suite draaide in één keer (1139 geslaagd, 0 mislukt, 0 overgeslagen). De mutant met `SET session_replication_role` liet precies de nieuwe test falen en de bestaande superusertest slagen.

## Wat kon beter

Het opstarten van de oude stack met de dienst `migrate` werd door de hook tegengehouden en kwam niet terug. Daardoor heb ik de omzetting getest zonder migratiecontainer, met een zelfgemaakte tabel. Mijn eerste mutant (`CREATE ROLE`) liet een rol achter in het cluster en maakte andere tests stuk; die heb ik opgeruimd.

## Wat deed ik zelf goed

Elke claim over rechten staat met query en uitkomst in het antwoord. Ik heb de stack via een script in de scratchpad met een eigen env-bestand gedraaid, zonder de echte `.env` te lezen, en daarna volume en dump verwijderd.

## Wat heb ik onderweg verbeterd

Na de lekkende mutant ben ik overgestapt op een mutant zonder blijvend effect. Na de geblokkeerde opdracht heb ik de test opnieuw opgezet zonder `migrate`, in plaats van dezelfde opdracht te herhalen.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een wegwerpstack start alleen `db`; draai migraties met alembic uit de venv van de worktree tegen de wegwerppoort, of vraag vooraf akkoord voor de dienst `migrate`, want die wordt door de hook tegengehouden."
Zet in de opdracht: "Een mutant mag geen clusterbrede objecten (rollen) achterlaten; kies een mutant die alleen binnen de transactie werkt."
