# Architectuurbesluiten

**Versie:** v1.16.6

De ADR's van de jaarplanner volgen de nummering van botenloodsbeheer waar het onderwerp overeenkomt. Nieuwe onderwerpen beginnen bij 016. Elke ADR noemt de versie van botenloodsbeheer waarvan hij is afgeleid.

| ADR | Onderwerp | Status |
|-----|-----------|--------|
| [001](ADR-001-inloggen.md) | Inloggen | Vastgesteld |
| [002](ADR-002-frontend.md) | Frontend | Vastgesteld |
| [005](ADR-005-tokens.md) | Robottokens voor de API | Vastgesteld |
| [006](ADR-006-log-en-opschonen.md) | Log en opschonen | Vastgesteld |
| [007](ADR-007-achtergrondtaken.md) | Achtergrondtaken | Vastgesteld |
| [009](ADR-009-configuratie.md) | Configuratie | Vastgesteld |
| [010](ADR-010-status-en-health.md) | Statuspagina en health | Vastgesteld |
| [011](ADR-011-bibliotheken.md) | Bibliotheken | Vastgesteld |
| [012](ADR-012-integratiecontainer-wordpress.md) | Integratiecontainer WordPress | Vastgesteld; open: bekende activiteit buiten het venster (#181) |
| [013](ADR-013-traefik.md) | Traefik | Vastgesteld |
| [015](ADR-015-rollen.md) | Rollen beheerder, bewerker en kijker | Vastgesteld |
| [016](ADR-016-planregels-en-activiteiten.md) | Planregels en activiteiten | Vastgesteld |
| [017](ADR-017-externe-kalenderbronnen.md) | Externe kalenderbronnen: vakanties en evenementen | Vastgesteld |

## Niet overgenomen

| ADR van botenloodsbeheer | Waarom niet |
|--------------------------|-------------|
| 003 Plaatsen en stabiele identiteit | De planner kent geen plaatsen of rekken |
| 004 Ledenbron en terugschrijven | Geen ledenbron in v1; e-boekhouden krijgt later een eigen ADR. Het patroon van de veiligheidsgrens van de helft staat in ADR-012 |
| 008 Opslag van foto's en logo | Geen uploads; het logo hoort bij de Dajaks-basis |
| 014 CSV-import en -export | Besluit van de stakeholder: geen CSV in v1. De eenmalige import van de planning staat in ADR-016 |

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | ADR-017 toegevoegd |
| v1.2.0 | 2026-12-23 | ADR-001, 002, 006, 007, 009, 010, 011, 013 en 015 vastgesteld voor milestone 1 |
| v1.3.0 | 2026-12-24 | ADR-016 en ADR-017 vastgesteld voor milestone 2 |
| v1.4.0 | 2026-12-28 | ADR-005 vastgesteld, ADR-012 deels, voor milestone 3 |
| v1.5.0 | 2026-12-28 | Ontwerppunten milestone 3: ADR-016 v1.12.0 (V4, V5, M3-04, M3-07), ADR-007 v1.4.0, ADR-006 v1.5.0 |
| v1.6.0 | 2026-12-28 | Aanvullingen uit de bouw: ADR-005 v1.3.0 (whitelist), ADR-016 v1.13.0 (andere datum) |
| v1.7.0 | 2026-12-28 | Aanvullingen uit de bouw van M3-02: ADR-005 v1.4.0 (401 of 403), ADR-009 v1.8.0, ADR-013 v1.6.0 (burst per IP) |
| v1.8.0 | 2026-12-28 | Aanvullingen uit de bouw van M3-07 en M3-08: ADR-016 v1.14.0 (lijst met mogelijkheden), ADR-002 v1.4.0 (script) |
| v1.9.0 | 2026-12-28 | Aanvulling uit de bouw van M3-04: ADR-016 v1.15.0 (rechten van `planner_taken` op `datum` en `einddatum`) |
| v1.10.0 | 2026-12-28 | Aanvulling uit de bouw van M3-05: ADR-010 v1.4.0 (drempel van 8 dagen voor de evenementen) |
| v1.11.0 | 2026-12-30 | Besluiten milestone 4 (V1 tot en met V10): ADR-012 v1.5.0 (containers, aanroepen en lezen vastgesteld), ADR-016 v1.17.0 (met F1), ADR-006 v1.6.0, ADR-009 v1.9.0 |
| v1.12.0 | 2026-12-30 | ADR-012 v1.6.0: Concepten en Concept dat blijft liggen vastgesteld na M4-01, grens van de lezing (#180), aanvullingen uit de bouw van M4-02 en M4-03; ADR-016 v1.18.0 (keuzes bewaren, M4-04) |
| v1.13.0 | 2026-12-30 | ADR-012 v1.6.1 (hooguit 1000 categorieën of tags per activiteit, #180); ADR-016 v1.19.0 (geïmporteerd idee: soort `overig`, lege commissie, M4-05) |
| v1.14.0 | 2026-12-31 | ADR-012 v1.6.2: contract van de concepten uitgewerkt voor M4-06 en M4-07 |
| v1.15.0 | 2026-12-31 | ADR-012 v1.6.3: aanvullingen uit de bouw van M4-07 (slugcontrole bij stap 1, antwoorden onder "elk ander antwoord"); ADR-009 v1.11.0 (`WP_WACHTWOORD_BESTAND`) |
| v1.16.0 | 2026-12-31 | ADR-012 v1.6.4: aanvullingen uit de bouw van M4-06 (dubbel `wp_id` als `onzeker`, grenzen van terugzetten en opnieuw openen, rechten op opdrachten) |
| v1.16.1 | 2026-12-31 | ADR-012 v1.6.5: 408 en 429 bij het maken van een concept zijn tijdelijk (besluit F3, #165) |
| v1.16.2 | 2026-12-31 | Aanvulling uit de bouw van M4-08: ADR-010 v1.5.0 (`geopend_op`, `concept_sinds`, drempel van de site), ADR-012 v1.6.6, ADR-016 v1.20.0 (blok Cursussen op de site) |
| v1.16.3 | 2026-12-31 | ADR-010 v1.5.1: vaste grens van 3 uur voor de site is een besluit van de stakeholder (#204) |
| v1.16.4 | 2026-12-31 | ADR-012 v1.6.7: grens van 3 pogingen per opdracht en toets van stap 1 bij het proefconcept (#206), codering van `[` (#207) |
| v1.16.5 | 2026-12-31 | ADR-012 v1.6.8: verschoven activiteit buiten het venster telt als verdwenen (#181) |
| v1.16.6 | 2027-01-02 | ADR-012 v1.6.9: grens van 32 MiB op alle antwoorden van één lezing (#190) |
