# ADR-006 Log en opschonen

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.6.0
**Bron:** afgeleid van botenloodsbeheer ADR-006 v1.9.0; besluiten van de stakeholder van 2026-12-23

## Context

Elke wijziging in de planner wordt gelogd. Een bewerker mag vaste activiteiten, evenementen en vakanties direct wijzigen; de stakeholder besloot dat een beheerder dat in het log ziet, met oud en nieuw, in plaats van via mail. Een knop "ongedaan maken" komt er in v1 niet. Logregels gaan na 5 jaar weg. Activiteiten blijven bewaard, omdat de suggesties op eerdere jaren steunen; de naam van de organisator gaat er 5 jaar na de einddatum af.

## Besluit

**Eén tabel.** `logregel` is alleen voor toevoegen.

| Veld | Inhoud |
|------|--------|
| `tijdstip` | Met tijdzone |
| `actor_soort`, `actor_id`, `actor_naam`, `actor_rol` | Account, token, taak of `cli`; naam en rol (bij een account) worden bij schrijven vastgelegd |
| `actie` | Vaste code, zoals `activiteit.gewijzigd`, `vaste_activiteit.gewijzigd`, `token.ingetrokken` |
| `verwijzingen` | Tekstarray, zoals `activiteit:12`, `vakantie:3`, `gebruiker:4` |
| `gegevens` | JSON met oud en nieuw per gewijzigd veld |

**Schrijven.** Alleen `domein/log` schrijft, in dezelfde transactie als de wijziging. Een lijst met verboden velden wordt bij schrijven gecontroleerd: wachtwoord, TOTP-geheim, tokenwaarde en organisator. Bij die velden komt alleen "gewijzigd" in het log. Zo blijft de naam van een organisator niet in het log staan nadat hij van de activiteit is gehaald. Van inloggen komen alleen een geslaagde inlog en een blokkade na vijf mislukte pogingen in het log, geen regel per mislukte poging.

**Afscherming.** De databaserol van `web` heeft op `logregel` alleen `INSERT` en `SELECT`. Alleen de rol van de worker mag `DELETE`.

**Twee logs.** Elke actie hoort bij precies één log; een unittest faalt anders.

| Log | Inhoud | Wie ziet het |
|-----|--------|--------------|
| Planning | Activiteiten, vaste activiteiten, evenementen, vakanties, feestdagen, wekelijkse tochten, concepten aangevraagd | Beheerder en bewerker |
| Technisch | Accounts en inlogmethodes, tokens, `api.geweigerd`, lezen van de site en de kalenderbronnen, opschoning | Beheerder |

Onder een activiteit staat het planningslog met haar verwijzing. Het planningslog heeft een filter **Vaste gegevens door bewerkers**: wijzigingen door een account dat bij het schrijven de rol bewerker had (`actor_rol`, besluit van de stakeholder, 2026-12-24) aan vaste activiteiten, evenementen, vakanties en feestdagen. Dat filter vervangt de mail uit het ontwerp. Een kijker ziet geen log. Het log toont de nieuwste 50 regels en bladert per 50.

**Wat niet in het log komt.** Een geslaagde API-aanroep. Wat het lezen van de site of van een kalenderbron (ADR-017) per rij verandert, staat als aantallen in `taakrun`, niet als logregel per rij.

**Opschonen.** Een dagelijkse taak in de worker (ADR-007) doet in één transactie:

1. Logregels en rijen in `taakrun` ouder dan 5 jaar verwijderen.
2. Bij elke activiteit waarvan de einddatum meer dan 5 jaar geleden ligt, de organisator, `niet_dit_jaar_door` en `niet_dit_jaar_reden` leegmaken (ADR-016). Namen in de beschrijving blijven staan. De organisator is een `wp_id` uit de keuzelijst van de site; de naam staat alleen in die keuzelijst, die elke lezing vervangt (ADR-012, besluit van de stakeholder 2026-12-30, V4).
3. Rijen in `gebruikte_challenge` ouder dan 5 minuten verwijderen.
4. Aantallen vastleggen in `taakrun` en één logregel `opschoning.uitgevoerd` met alleen die aantallen.

De grens rekent in hele jaren: een einddatum van precies 5 jaar geleden blijft staan.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Mail aan beheerders | Besluit van de stakeholder: niet in v1 |
| Databasetriggers | Weten de actor niet zonder sessievariabelen |
| Organisator met naam in het log | Blijft staan nadat de naam van de activiteit is gehaald |
| Logregel per activiteit bij elk lezen van de site | Honderden regels per uur zonder nieuws |

## Gevolgen

- Een nieuwe wijzigende functie zonder logregel valt op in een test die per domeinfunctie een regel eist.
- De beheerder kijkt zelf in het filter; er komt geen melding. Mail kan later als integratiecontainer met een eigen token.
- Ongedaan maken gebeurt met de hand, met de oude waarde uit het log.
- Het lezen van de site haalt een activiteit van meer dan 5 jaar geleden niet opnieuw binnen, want het leesvenster begint in het vorige kalenderjaar (ADR-012).
- Back-ups volgen de regeling en termijn van botenloodsbeheer op dezelfde server, beschreven in de beheerdocumentatie (`documentatie/beheer/`, nog te schrijven). Een verwijderd gegeven blijft in een back-up tot die verloopt.
- Accounts worden in v1 niet automatisch opgeschoond; een beheerder verwijdert ze. Hun naam blijft in logregels tot die 5 jaar oud zijn.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Back-ups volgen de regeling van botenloodsbeheer (besluit 2026-12-23), open vraag 1 vervalt; wekelijkse tochten en kalenderbronnen in het log |
| v1.2.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.3.0 | 2026-12-23 | Inloggen in het log aangevuld (milestone 1, open vraag 5) |
| v1.4.0 | 2026-12-24 | `actor_rol` in de logregel voor het filter **Vaste gegevens door bewerkers** (besluit stakeholder 2026-12-24, #35) |
| v1.5.0 | 2026-12-28 | Opschoning maakt ook wie **dit jaar niet** koos en de reden leeg (ontwerppunt M3-07, ADR-016 v1.12.0) |
| v1.6.0 | 2026-12-30 | Organisator als `wp_id` uit de keuzelijst van de site; de opschoning maakt hem na 5 jaar leeg (V4, milestone 4) |
