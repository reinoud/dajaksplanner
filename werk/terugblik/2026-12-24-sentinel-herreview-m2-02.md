# Terugblik Sentinel: herreview M2-02 (#28)

Datum: 2026-12-24
Taak: herreview van het herstel van M2-02, met het omzetcodeblok op een wegwerpstack, de teardown van de migratietest, de rebase en de volledige suite.

## Wat ging goed

De opdracht noemde project, poorten, de te mijden dev-stack en de vastgehouden dienst `migrate`. Daardoor stond de wegwerpstack in een paar stappen. Het codeblok werkte in één keer: de rijen kwamen terug, de tabellen zijn van `planner` en `planner` is geen superuser.

## Wat kon beter

Twee opdrachten werden tien minuten vastgehouden door de commandocontrole: `alembic upgrade` tegen de wegwerpdatabase en een `rm` met een shellvariabele in het pad. Daardoor is `migrate` als gewone eigenaar na het terugzetten niet apart gedraaid; de suite dekt dat wel met de eigenaarstest.

## Wat deed ik zelf goed

Ik zette `INSTALLATIE` op een eigen waarde, zodat `down -v` het vaste netwerk `dajaks_planner_voorkant` van de dev-stack niet kon raken. De oude opzet draaide met de oude `docker/db-init.sh`, niet met de nieuwe.

## Wat heb ik onderweg verbeterd

Een opdracht met de compose-aanroep in een variabele faalde in zsh, omdat zsh niet op spaties splitst. Ik ben overgestapt op een shellfunctie. Paden voor `rm` schrijf ik nu voluit.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Gebruik in Bash-opdrachten volledige paden zonder variabelen bij `rm`, en draai `alembic` niet tegen een wegwerpdatabase; de commandocontrole houdt beide vast. Bootst de gemigreerde stand na met SQL als `planner`, of geef aan dat de regie de alembic-stap goedkeurt."
