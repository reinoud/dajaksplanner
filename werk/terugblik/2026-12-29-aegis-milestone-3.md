# Terugblik aegis, statische analyse milestone 3

**Datum:** 2026-12-29
**Taak:** statische securityanalyse na milestone 3 (DoD-punt in `werk/backlog/milestone-3-koppelingen.md` §1), rapport `werk/review/2026-12-29-aegis-milestone-3.md`, issues #145, #146 en #147.

## Wat ging goed

De opdracht noemde de bekende issues, de nieuwe bestanden en de ADR's per nummer, dus ik hoefde niets dubbel te melden. Het rapport van M2 als model en de fixtures `gemigreerde_db` en `als_rol` maakten de rechtencontrole in één bestand mogelijk. De bestaande tests in `tests/test_api.py` dekken de controle per aanroep al per reden; daar kon ik naar verwijzen in plaats van opnieuw te reproduceren.

## Wat kon beter

De achtergrond uit de hoofdsessie bevatte een verwarrende tijdlijn van de uitrol (een ingetrokken token en daarna status 200). Zonder het volledige technisch log kon ik niet vaststellen welk token in `goed` staat. Ik heb het als open vraag in het rapport gezet, met een controle op `/status`. De issuenummers kende ik pas na het aanmaken; ik had ze in het rapport eerst geraden.

## Wat deed ik zelf goed

Elke claim over databaserechten heeft een query en een uitkomst, met 15 weigeringen en 4 positieve controles. De bevindingen zijn proportioneel gehouden: een controle in `bijwerken.md` in plaats van een egress-proxy of extra container.

## Wat heb ik onderweg verbeterd

Mijn eerste rechtenscript faalde op twee eigen fouten (een gesloten stdout en `has_sequence_privilege` op tabellen zonder `CASE`). Een verkeerde verwachting (dat `planner_web` een intrekking niet kan terugdraaien) heb ik geschrapt, omdat dat restrisico #105 is.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Plak geen tijdlijn van een uitrol als achtergrond zonder het volledige technisch log; noem alleen de vraag die het agent moet beantwoorden, of zeg dat de uitrol buiten scope valt."
