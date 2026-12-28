# Terugblik Sentinel, herreview herstel M3-01

Datum: 2026-12-28
Taak: herreview van het herstel in `_netwerk` (IPv6-whitelist die `::ffff:0:0/96` overlapt), branch `feature/89-robottokens`.

## Wat ging goed

De opdracht was klein en precies: diff, contract, mutanten, database en omgeving stonden erin. Beide mutanten werden gedood: zonder de `if` falen de drie nieuwe gevallen, met `subnet_of` faalt `::/32`. De volledige suite slaagde: 1642 geslaagd, 0 mislukt, 0 overgeslagen, E2E inbegrepen.

## Wat kon beter

ADR-005, alinea "Geldigheid en whitelist", noemt de nieuwe weigering niet; alleen de beheerdocumentatie is bijgewerkt. Dat staat niet in de diff en de opdracht vroeg er niet naar.

## Wat deed ik zelf goed

Mutanten in volledige kopieën in de scratchpad, met `app.__file__` gecontroleerd zodat zeker de mutant werd getest, en de venv van de worktree direct aangeroepen zodat niets in de worktree veranderde.

## Wat heb ik onderweg verbeterd

Eerst gekeken hoe de whitelist bij een aanroep wordt toegepast (`tokens.py:172`), om te bepalen of `overlaps` de juiste grens is en `::1` als toegestane grens blijft werken.

## Wat kan structureel beter

Zet in de opdracht: "Wijzigt het herstel een regel uit een ADR-alinea, noem dan of die alinea in dezelfde diff wordt bijgewerkt of bewust niet."
