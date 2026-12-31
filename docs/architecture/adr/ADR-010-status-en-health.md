# ADR-010 Statuspagina en health

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.5.1
**Bron:** afgeleid van botenloodsbeheer ADR-010 v1.4.0; besluiten van de stakeholder van 2026-12-23

## Context

Docker heeft healthchecks nodig, en een beheerder wil zonder servertoegang zien of de worker draait, of de site gelezen wordt en of concepten aankomen. De pagina toont geen geheimen en geen planning.

## Besluit

**Health**, zonder inloggen, alleen via Traefik:

| Endpoint | Controle | Antwoord |
|----------|----------|----------|
| `GET /health/live` | Proces antwoordt | 200 `{"status": "ok"}` |
| `GET /health/ready` | `SELECT 1` en de migratieversie is de verwachte head | 200 of 503, alleen `ok` of `niet gereed` |

**Healthchecks in compose:** `web` en `api` op `/health/live`, `db` met `pg_isready`, `worker` met `flask taken gezond` (hartslag jonger dan 2 minuten). `web`, `api` en `worker` starten na een gezonde `db` en een afgeronde `migrate`. De integratiecontainers (ADR-012, ADR-017) starten na een gezonde `api` en hebben geen eigen healthcheck; de statuspagina laat zien of ze werken.

**Statuspagina.** `GET /status` en `GET /status.json` uit één functie, alleen voor een beheerder (ADR-015).

| Onderdeel | Waarschuwing bij |
|-----------|------------------|
| Applicatie-, database- en migratieversie | Andere migratieversie dan verwacht (fout) |
| Hartslag van de worker | Ouder dan 2 minuten |
| Laatste opschoning en ideeënrun | Mislukt |
| Laatste keer site gelezen: tijdstip, resultaat, aantallen, reden uit de vaste lijst | Mislukt, of geslaagd langer dan 3 uur geleden (3 keer het interval van 60 minuten uit de compose-bestanden; de planner kent `LEES_INTERVAL` van de container niet, dus de grens staat vast in code, M4-08; besluit van de stakeholder, 2026-12-31, #204: een ander interval verschuift de grens niet) |
| Concepten: open, mislukt en onzeker | Open langer dan 10 minuten sinds `opdracht.geopend_op` (gezet bij aanmaken, opnieuw openen en opnieuw klaarzetten, niet `aangemaakt_op`); elke mislukte of onzekere. Alleen opdrachten van activiteiten op concept; de waarschuwing is één regel per soort met het aantal (M4-08) |
| Concepten die op concept staan | Langer dan 30 dagen op concept, gerekend vanaf `activiteit.concept_sinds` (gezet bij klaarzetten, leeg bij terugzetten op klaar), één regel met het aantal (ADR-012, M4-08) |
| Laatste lezing van vakanties en van evenementen: tijdstip, resultaat, aantallen, reden | Mislukt, of geslaagd langer dan 3 dagen geleden (vakanties) of 8 dagen geleden (evenementen, die eens per week gelezen worden, ADR-017) |
| `CONCEPTEN_INGESCHAKELD` | Geen |
| Laatste aanroep per robottoken; tokens die binnen 31 dagen verlopen | Een token dat binnen 31 dagen verloopt |
| Opgeslagen TOTP-geheimen | Een of meer die niet met `TOTP_SLEUTEL` te ontsleutelen zijn: alleen het aantal accounts, geen sleutel, geheim of naam. De pagina probeert ze bij het openen te ontsleutelen; er is geen opgeslagen toestand (M2-04, #19) |
| Vakanties bekend tot | Eerder dan het eind van de horizon van 18 maanden |

**Fouten zonder geheimen.** Worker en API leggen alleen de foutklasse en een vaste omschrijving vast. De integratiecontainers sturen ruwe fouttekst alleen geschoond naar stdout. Een test zet een herkenbaar nepwachtwoord in de omgeving van een integratiecontainer en controleert dat het niet op de statuspagina en niet in `taakrun` staat.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Eén health endpoint | Een databasestoring mag `web` niet laten herstarten |
| Prometheus | Geen monitoringstack bij een vereniging |
| Statuspagina voor bewerkers | Versies en storingen helpen een aanvaller; bewerkers hebben er niets aan |

## Gevolgen

- De waarschuwing over vakanties betekent dat de rijksoverheid nog geen volgend schooljaar publiceert (ADR-017); de beheerder hoeft niets in te voeren.
- Een monitor van buiten kan `/health/ready` gebruiken zonder account.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Kalenderbronnen, concept ouder dan 30 dagen, betekenis van de vakantiewaarschuwing |
| v1.2.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.3.0 | 2026-12-24 | Waarschuwing bij onleesbare TOTP-geheimen, zonder opgeslagen toestand (M2-04) |
| v1.4.0 | 2026-12-28 | Drempel van 8 dagen voor de evenementen: bij een bron die eens per week leest, zou 3 dagen steeds waarschuwen (M3-05, #92) |
| v1.5.0 | 2026-12-31 | Uit de bouw van M4-08 (#166): de termijnen van opdrachten en concepten rekenen op `geopend_op` en `concept_sinds` (migratie 0021) in plaats van `aangemaakt_op`; de drempel voor de lezing van de site is vast 3 uur in plaats van 3 keer `LEES_INTERVAL`; één regel per soort met het aantal; alleen activiteiten op concept |
| v1.5.1 | 2026-12-31 | De vaste grens van 3 uur voor de lezing van de site is een besluit van de stakeholder (#204); `web` krijgt geen `LEES_INTERVAL` |
