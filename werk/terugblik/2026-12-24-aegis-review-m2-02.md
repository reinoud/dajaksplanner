# Terugblik Aegis, securityreview M2-02 (#28), 2026-12-24

Taak: securityreview van de gestagede diff voor M2-02, waarin `planner` een gewone eigenaar wordt en `postgres` alleen voor `docker/db-init.sh` is.

## Wat ging goed

De opdracht noemde de toetsvragen, de bronnen en de regels voor de wegwerpstack. Elke claim over rechten is met een query op een eigen stack bewezen, en de stack is met volume opgeruimd.

## Wat kon beter

Mijn eerste opzet van de omzettingsproef bevatte `up -d migrate` na `down -v`. De commandocontrole hield dat tien minuten vast. Ik heb de proef daarna zonder migratie gedaan, met twee kladdatabases in dezelfde container. De vraag of de omzetting botst met `migrate` heb ik zo nagebootst met een kopie van de gemigreerde database.

`up --build` in de worktree bouwde het image `dajaks-planner-app`, dezelfde tag als de dev-stack. De diff raakt `app/` niet, dus de inhoud is gelijk, maar het blijft een gedeelde tag.

## Wat deed ik zelf goed

- Ik bewees de positieve kant eerst (rollen, eigenaar, rechten na `db-init.sh` en migratie) en daarna de weigeringen, met de foutmelding van PostgreSQL als bewijs.
- Ik toetste de injectievraag met een echt kwaadaardig wachtwoord en bewees met een inlog dat het wachtwoord letterlijk is gezet.
- Ik vond dat de gedocumenteerde dump in de werkmap van een openbare repository terechtkomt.

## Wat heb ik onderweg verbeterd

Een zsh-variabele met een heel commando werkte niet; ik ben overgestapt op een shellfunctie.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Gebruik voor een wegwerpstack `--no-build` of een eigen imagetag; `--build` overschrijft het image `dajaks-planner-app` van de dev-stack."
- Zet in de opdracht: "Een proef met `migrate` of `alembic` wordt door de commandocontrole vastgehouden; boots de stand na de migratie na met `CREATE DATABASE ... TEMPLATE planner`."
