# ADR-007 Achtergrondtaken

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.5.0
**Bron:** afgeleid van botenloodsbeheer ADR-007 v1.5.2; besluiten van de stakeholder van 2026-12-23

## Context

Twee taken draaien buiten het webproces: de opschoning (ADR-006) en het aanvullen van ideeën tot 18 maanden vooruit (ADR-016). Beide duren bij een paar honderd activiteiten enkele seconden. Het lezen van de site, de vakanties en de evenementen en het maken van concepten doen de integratiecontainers (ADR-012, ADR-017), niet de worker.

## Besluit

De container `worker` draait hetzelfde image als `web` met `flask taken draai`, een eenvoudige lus:

1. Elke 15 seconden kijken of er werk is.
2. Na `OPSCHOON_TIJDSTIP` (standaard 04:00), als die taak vandaag nog niet draaide: eerst `opschoning`, daarna `ideeen`. Een mislukte run telt als run van die dag.
3. Per taak een PostgreSQL advisory lock (sleutel 1 opschoning, 2 ideeën), zodat een taak nooit dubbel draait. `web` neemt sleutel 2 als transactieslot bij elke wijziging van een vaste activiteit, een vakantie of een idee (ADR-016).
4. Start, einde, resultaat, aantallen en een vaste foutomschrijving in `taakrun`.
5. Na elke ronde de hartslag bijwerken. De hartslag is één rij in `taakrun` met `taak` `hartslag`, die elke ronde dezelfde kolom `bijgewerkt_op` bijwerkt; er komt geen rij per ronde bij. `flask taken gezond` leest die rij uit de database en meldt ongezond als hij ontbreekt of ouder is dan 2 minuten.

Een run is één rij die van `bezig` naar `geslaagd` of `mislukt` gaat. De opschoning (ADR-006) verwijdert runs ouder dan 5 jaar, maar niet de hartslagrij.

De taak `ideeen` roept de planregels aan (ADR-016) en voegt ontbrekende ideeën en feestdagen toe. Daarna rekent ze de ideeën van vaste activiteiten met overslaan opnieuw uit, zodat een geïmporteerde vakantie doorwerkt; ze verwijdert daarbij geen idee. Ze wijzigt geen activiteit met een andere status dan idee. Een bewerker die een vaste activiteit wijzigt, laat `web` dezelfde functie direct voor die activiteit draaien; de worker vangt de rest op.

De lus vangt elke fout per taak af en draait door. Bij `SIGTERM` maakt hij de lopende taak af. Tijden gelden in `TZ` (standaard `Europe/Amsterdam`).

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Celery of RQ met Redis | Extra container voor twee taken per dag |
| Cron in de container | Lost het schema op, niet de hartslag |
| Ideeën berekenen bij elk tonen van de kalender | Schrijft bij lezen, en de kalender wordt traag |

## Gevolgen

- De databaserol `planner_taken` heeft alleen wat de taken gebruiken: `logregel` en `taakrun` lezen, aanmaken en verwijderen, en in `taakrun` de kolommen `status`, `beeindigd_op`, `aantallen`, `foutmelding` en `bijgewerkt_op` bijwerken; `activiteit` aanmaken, lezen (alle kolommen behalve `organisator`, #48) en alleen `datum`, `einddatum`, `niet_dit_jaar_door`, `niet_dit_jaar_reden` en `organisator` bijwerken (de opschoning maakt de organisator leeg zonder hem te lezen, ADR-006; verwijderen mag de rol niet); vaste gegevens lezen; `feestdag` aanmaken; `gebruikte_challenge` lezen en verwijderen (`planner_web` leest en voegt toe). Op accounts en tokens heeft ze niets.
- Een gemiste dag wordt niet ingehaald; de volgende run vangt alles op.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Kalenderbronnen lezen in integratiecontainers, niet in de worker (ADR-017) |
| v1.2.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.3.0 | 2026-12-23 | Hartslag als één rij in `taakrun`; `planner_taken` mag een run bijwerken (kolomrechten); rechten op `gebruikte_challenge` (M1-07) |
| v1.4.0 | 2026-12-28 | Taak `ideeen` herrekent ideeën met overslaan; `web` neemt sleutel 2 als transactieslot (ontwerppunt M3-04, ADR-016 v1.12.0) |
| v1.5.0 | 2026-12-30 | Rechten van `planner_taken` op `activiteit` volgens de migraties: aanmaken, lezen zonder `organisator` (#48, M4-04), bijwerken van vijf kolommen; de tekst "lezen, aanmaken en bijwerken" was ruimer dan de database sinds `0009` |
