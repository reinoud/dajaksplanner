# Terugblik apex: voorstel milestone 3

**Datum:** 2026-12-28
**Taak:** voorstel voor milestone 3 in `werk/backlog/milestone-3-koppelingen.md`

## Wat ging goed

De bronvolgorde in de opdracht was helder. Met §5 van milestone 2, de ADR's en de issuelijst lag de omvang snel vast. De lijst "gebouwd en niet gebouwd" voorkwam stories op iets wat al bestaat.

## Wat kon beter

Het woordbudget van 3000 was krap voor elf stories met tabellen, plus een issuetabel en een vragentabel. Ik zat op 3002 en moest schrappen. De inhoud van het dashboard staat in geen enkele ADR; dat bleek pas bij het schrijven van de story.

## Wat deed ik zelf goed

Ik vond een tegenstrijdigheid in ADR-016: "meeschuiven bij `relatief`" botst met het besluit dat `relatief` rekent vanaf de berekende datum. Die staat nu als blokkerende vraag V5. Ook zag ik dat ADR-017 (vastgesteld) steunt op delen van ADR-012 (Voorstel), en dat staat als V3.

## Wat heb ik onderweg zelf verbeterd

Ik heb `planner_api` in M3 beperkt tot de rechten voor tokens en kalenderbronnen, en het herrekenen van #46 als ontwerppunt bij foundation gelegd, zodat de API geen recht op `activiteit` nodig heeft vóór milestone 4. Een verzonnen detail over trainingsavonden in V6 heb ik geschrapt.

## Wat kan structureel beter

Zet in de opdracht: "Noem per onderdeel dat milestone 2 naar deze milestone schoof of een ADR de inhoud beschrijft; zo niet, dan is het een open vraag vóór de stories." En: "Geef bij meer dan acht stories een woordbudget per story (bijvoorbeeld 180 woorden met tabel) in plaats van alleen een totaal."
