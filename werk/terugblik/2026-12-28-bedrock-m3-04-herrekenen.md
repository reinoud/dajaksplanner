# Terugblik bedrock, M3-04 herrekenen en races (#46, #47)

**Datum:** 2026-12-28
**Taak:** ideeën herrekenen na een wijziging van vakanties, met de races uit #47 (branch `feature/46-herrekenen`)

## Wat ging goed

- Het ontwerp uit ADR-016 ("Eén slot voor ideeën") paste op de bestaande code zonder nieuwe laag: één functie `ideeen.slot()`, één helper `herreken_overslaan` en één foutafhandeling per blueprint (`app.web.vang_tegelijk`).
- De races zijn in één thread te testen: de tweede partij draait in een eigen app-context op het moment tussen laden en flush (`tussendoor` in `tests/test_herrekenen.py`). Geen mock van de database, geen threads.
- Het wachten van 10 seconden is getest zonder te wachten: `ideeen.SLOT_WACHTEN` staat in de tests op 200 ms, en een aparte test leest `SHOW lock_timeout` na `slot()` en eist `10s`.
- 40 mutanten (31 voor web, 9 voor de taak en de migratie), alle gevangen door de test die ervoor bedoeld is. De taak draait in de tests als `planner_taken`, dus een te breed UPDATE of een DELETE valt op als mislukte run.

## Wat kon beter

- De herrekening in de taak `ideeen` kon eerst niet: `planner_taken` had op `activiteit` alleen SELECT en INSERT (0009) en UPDATE op twee kolommen (0013), terwijl ADR-007 "bijwerken" zegt. Gemeld; na akkoord gebouwd met migratie `0017` (alleen `UPDATE (datum, einddatum)`, `down_revision` voorlopig `0015`). Dat kostte een tweede ronde.
- De taak wijzigt alleen `datum` en `einddatum`. Een idee waarvan de vaste activiteit een andere naam kreeg buiten `web` om, houdt die oude naam tot `web` herrekent. Dat volgt uit de beperkte GRANT en is bewust.
- Mijn eerste test van "andere datum" faalde om een verkeerde reden: de CSRF-helper `post` laadt eerst het scherm, en dat roept dezelfde functie aan waar de haak op zat.

## Wat deed ik zelf goed

- De rechten van `planner_taken` gecontroleerd vóór het bouwen van de worker-kant, in plaats van op een falende test te wachten, en direct gemeld.
- Een overlevende mutant (het filter op overslaan) omgezet in een sterkere test: de logregel noemt alleen de geraakte vaste activiteiten.
- Het slot ook in `verzet` gezet, omdat die het formulier vóór `wijzigen` leest, met een eigen test.

## Wat heb ik onderweg verbeterd

- `slot()` gebruikt `session.scalar` met `set_config('lock_timeout', :t, true)` in plaats van `SET LOCAL`: geparametriseerd, en het vangnet in `tests/test_log.py` (geen `execute` zonder logregel) blijft schoon.
- `expire_all()` na het slot, omdat `session.get(..., with_for_update=True)` een al geladen object niet ververst; de test `test_na_het_slot_leest_web_wat_een_ander_net_opsloeg` bewijst dat.
- De optie `verwijderen=False` voor de taak weer weggehaald zolang de worker-kant wacht: geen code voor later.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Controleer vóór de bouw met de migraties (`GRANT ... TO planner_taken`) of de rol de kolommen mag bijwerken die de taak gaat wijzigen; de tekst van ADR-007 volstaat niet."
- Zet in de opdracht: "Een haak op een functie die ook het scherm aanroept, installeer je pas na het ophalen van het CSRF-token (`csrf(client, pad)`), niet via `post`."

## Herstelronde na de reviews

Vier kleine punten van sentinel en aegis verwerkt. De 409 schrijft nu een waarschuwing met alleen route en soort fout (AEG-04-01). Drie nieuwe tests: `web` verwijdert een idee dat buiten het venster schuift (S1), de wachttijd geldt alleen binnen de transactie (E6, op dezelfde verbinding na de commit), en de logregel bevat geen SQL. De handleiding noemt de 409 bij evenementen, feestdagen en tochten (S2). Les: een vlag die gedrag splitst (`door_taak`) heeft een test nodig voor elke kant, niet alleen voor de kant die nieuw is. Zet in de opdracht: "Krijgt een functie een vlag, test dan beide waarden bij elke aanroeper."
