# Proef: de draaiende container maakt concepten via de echte API

Datum: 2026-12-31. Opsteller: Bedrock. Commit `faca533` (main). Bron: ADR-012 (Concepten, Contract van de concepten).

## Opzet

Dev-stack opnieuw gebouwd vanaf `main` (migraties op 0020), profiel `integratie`. Robottoken met `site:importeren` en `concepten:verwerken`, applicatiewachtwoord van `planner-test` (Medewerker) in `secrets/`, `CONCEPTEN_INGESCHAKELD=aan` op `web`. De beheerder is Bram, via de testclient in de `web`-container (de echte routes, een sessie op zijn account). Alle namen zijn verzonnen.

## Uitkomst

| # | Controle | Uitkomst |
|---|----------|----------|
| 1 | Proefconcept | Geslaagd |
| 2 | Cursus via Klaar voor de site | Geslaagd |
| 3 | Gepubliceerde les | Geslaagd |
| 4 | Fout wachtwoord | Deels: afwijking van de opdracht, wel volgens ADR |
| 5 | Geen wachtwoord of inlogkop | Geslaagd |

## Per controle

**1.** `flask concepten proef 9` meldde slug `planner-6b4d557bb59471cc`. Eén minuut later: opdracht 1 `gelukt`, `wp_id` 44 (containerlog: `Resultaat doorgegeven: opdracht 1 gelukt, status 200`). Met wp-cli: slug gelijk, status `draft`, titel `🛶 🛶 Proefles vlakwater` (niveau 2).

**2.** POST `/klaar-voor-de-site/kiezen` als Bram (GET 200, POST 302): "4 nieuwe opdrachten". Na één ronde vier opdrachten `gelukt` (`wp_id` 45 tot 48) en vier concepten `draft` met titel `Proefcursus kennismaking, les 1 van 4` tot `les 4 van 4`, elk met een eigen slug.

**3.** Les 1 (45) met wp-cli gepubliceerd, lezing aangevraagd via de pagina. Het aantal activiteiten bleef 11 voor en na. Opdracht 2 kreeg `gepubliceerd = true`; de activiteit staat op `concept` zonder nieuwe rij.

**4.** Wachtwoord vervangen door een onjuiste waarde, activiteit 10 klaargezet. Twee rondes: logregel `Opdracht 6: WordPress gaf geen bruikbaar antwoord`, opdracht blijft open, geen `mislukt`. Dat volgt ADR-012 regel 73 (stap 1, 401: niets melden); `site_geweigerd` hoort bij 401 of 403 in stap 2 (regel 76). De opdracht verwachtte `mislukt`; met een fout wachtwoord is dat niet te bereiken, omdat het zoeken al faalt. Niet getoond: een 401 of 403 bij het maken zelf (geen aanleiding gevonden zonder WordPress aan te passen).

Wel getoond, zonder dubbel:
- Goed wachtwoord terug: opdracht 6 `gelukt`, `wp_id` 50, één concept met die slug.
- Opdracht 3 (les 2) met SQL op `onzeker`/`site_onleesbaar` gezet, `wp_id` leeg, en via de knop heropend (POST 302): `gelukt` met `wp_id` 46, het bestaande concept; één concept met die slug.

**5.** Logs van `integratie-wordpress`, `api`, `web`, `worker` en `traefik` en een dump van `taakrun` en `logregel` (352 regels) doorzocht op het wachtwoord, het onjuiste wachtwoord, het token, hun base64-vorm met gebruikersnaam en op `authorization` of `basic <base64>`: 0 treffers overal. De containerlog telt 12 regels.

## Bevindingen

1. **Opdracht wijkt af van de ADR** bij punt 4 (zie boven). Beslissing voor de regie: de opdracht herformuleren, niet de code.
2. **Een keuze die de planner niet kent** (locatie 999999) blijft uit de opdracht; zo kwam activiteit 12 gewoon als `gelukt` door. Dat staat in de handleiding.
3. Geen fouten in de code gevonden.

## Opgeruimd

Alle 7 concepten met een `planner-`slug en alle applicatiewachtwoorden in de test-WordPress verwijderd (0 en 0). `secrets/wp_app_wachtwoord` is weg. `web` en `integratie-wordpress` draaien weer zonder account en met `CONCEPTEN_INGESCHAKELD=uit`. In de dev-database blijven 7 verzonnen opdrachten staan met `wp_id`'s van verwijderde concepten, en de stack draait. `secrets/api_token_wordpress` blijft (gitignored). Git is schoon.
