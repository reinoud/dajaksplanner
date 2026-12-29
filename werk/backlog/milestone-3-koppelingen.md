# Backlog milestone 3: koppelingen

**Project:** Dajaks jaarplanner
**Versie:** v0.2.3
**Datum:** 2026-12-28
**Opgesteld door:** apex
**Status:** afgestemd met de stakeholder op 2026-12-28; issues in GitHub-milestone M3

## 1. Doel en definition of done

Milestone 3 zet de API en de robottokens op en laat de planner schoolvakanties en evenementen in de stad zelf lezen. Een bewerker hoeft vakanties dan niet meer over te typen, en W7 verschijnt pas na wat de rijksoverheid heeft gepubliceerd. Daarnaast komen de planfuncties die milestone 2 naar hier schoof: andere datum, dit jaar niet, toch plannen, `waarschuwing.js` en het dashboard. De koppeling met WordPress stelt apex voor als milestone 4 (vraag V1).

De milestone is af als (alle punten gehaald op 2026-12-29; bewijs in #98, `werk/review/2026-12-29-aegis-milestone-3.md` en `werk/retrospective/2026-12-29-milestone-3.md`):

- [x] M3-01 tot en met M3-11 gemerged zijn op `main`, en elk issue met "mee" uit §6 ook, elk gesloten met commit, test en bewijs;
- [x] de volledige suite slaagt, met het aantal overgeslagen tests genoemd; E2E met Playwright, happy en unhappy flow, voor elk nieuw scherm;
- [x] een test `app/api/openapi.yaml` vergelijkt met de routes en de spec valideert (ADR-011);
- [x] de test op `app.url_map` voor elke nieuwe route 403 geeft als kijker en bewerker, behalve voor de bewust geopende routes (ADR-015);
- [x] de proeven uit ADR-013 die `api` en `intern` raken, slagen in `tests/proxy/` en op de server;
- [x] de stakeholder tokens en API heeft beoordeeld (M3-10) en geen bevinding met `ernst:hoog` openstaat;
- [x] aegis de statische analyse na de milestone heeft gedaan en de bevindingen in issues staan;
- [x] `api`, `integratie-rijksoverheid` en `integratie-uitdordrecht` na akkoord op de server draaien en `/status` voor beide bronnen een geslaagde lezing toont;
- [x] `README.md`, `CHANGELOG.md` en `documentatie/` bijgewerkt zijn, met tokens, secrets en integratiecontainers in `documentatie/beheer/`.

## 2. Uitgangspunten

- Rollen volgens ADR-015: beheerder Bram, bewerker Wies, kijker Kees. Omvang volgens overlay §3.
- ADR-005 is vastgesteld op 2026-12-28 (V2). Van ADR-012 zijn het image, de grenzen en de testopstelling vastgesteld (V3); de rest volgt bij milestone 4. ADR-002, 006, 009, 010, 013, 015, 016 en 017 zijn vastgesteld. V5, de inhoud van het dashboard (V4) en de ontwerppunten van M3-04 en M3-07 staan in ADR-016 v1.12.0, met ADR-007 v1.4.0 en ADR-006 v1.5.0.
- Al gebouwd: `vakantie` en `evenement` met `herkomst` en `bron_sleutel`, `taakrun`, `/status`, recente inlog, de waarschuwingen in `app/planregels/`, de Traefik-labels voor `voorkant` en `tests/proxy/`.
- Niet gebouwd: `app/api/`, de rol `planner_api`, het netwerk `koppeling`, het entrypoint `intern`, een integratie-image en de testopstelling met The Events Calendar.
- Elke nieuwe tabel krijgt een model en een migratie met rechten per rol, getoetst als die rol.
- Testdata is verzonnen, zoals "Testvakantie", "Proefles vlakwater" en token `test-rijksoverheid`.
- #11 sluit eerst met de terugzettoets; M3-11 bouwt op die uitrol.

## 3. Stories in bouwvolgorde

Twee lijnen: de koppeling (M3-01 tot en met M3-05, M3-10, M3-11) en de planfuncties (M3-06 tot en met M3-09). Het issuenummer komt na akkoord achter het ID.

### M3-01 Robottokens (#89)

**Label:** `feature` · **Aegis:** ja (tokens)
**Story:** Als beheerder wil ik per integratiecontainer een robottoken maken, bekijken en intrekken, zodat elke container alleen zijn eigen recht heeft.
**ADR's:** 005 (`ADR-005-tokens.md`), 015, 006, 010 (`ADR-010-status-en-health.md`), 001 (`ADR-001-inloggen.md`)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een shell in `web` | `flask token robot test-rijksoverheid --recht vakanties:importeren` | Waarde met `djp_` één keer getoond; de database bewaart prefix en SHA-256 |
| 2 | Bram | `/tokens` openen | Naam, rechten, whitelist, vervaldatum, laatst gebruikt; nooit waarde of hash; Wies en Kees 403 |
| 3 | Geen recht, `--dagen 1200` of whitelist `0.0.0.0/0` | Maken | Geweigerd met uitleg |
| 4 | Bram zonder recente inlog | Intrekken op `/tokens` | Eerst opnieuw inloggen; daarna ingetrokken met logregel `token.ingetrokken` |
| 5 | Een token dat binnen 31 dagen verloopt (ADR-005, ADR-010) | `/status` | Waarschuwing zonder waarde |

**Tabellen en rollen:** nieuw `robottoken`; beheerder. `planner_web` mag lezen en intrekken.

### M3-02 Container `api` achter het entrypoint `intern` (#90)

**Label:** `feature` · **Aegis:** ja (API, externe invoer)
**Story:** Als beheerder wil ik een aparte container `api` die alleen via het interne entrypoint van Traefik bereikbaar is, zodat een integratiecontainer de planner aanroept zonder `web` of de database te raken.
**ADR's:** 013 (`ADR-013-traefik.md`), 009 (`ADR-009-configuratie.md`), 005, 010, 011 (`ADR-011-bibliotheken.md`), 015

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een geldig token via `intern` | `GET /api/v1/ik` | 200 met token, rechten en `verloopt_op`; `laatst_gebruikt_op` bijgewerkt, geen logregel |
| 2 | Verlopen, ingetrokken, buiten de whitelist of zonder recht | Aanroep | 401 of 403 zonder reden; logregel `api.geweigerd` met tokennaam en reden |
| 3 | Geen geldige `X-Planner-Proxy` | `http://api:8000/api/v1/ik` | 404; `/health/` blijft bereikbaar |
| 4 | De publieke router | `https://DOMEIN/api/v1/ik` | 404 |
| 5 | 12 aanroepen in een seconde; een body van 2,1 MB | Aanroep | 429 met `Retry-After`; 413 als JSON |

**Tabellen en rollen:** nieuwe databaserol `planner_api` met alleen de rechten die de API nu gebruikt (`robottoken` lezen, `laatst_gebruikt_op` bijwerken, `logregel` schrijven, `alembic_version` lezen); de rechten op `vakantie` en `evenement` komen met M3-03 en M3-05. Compose met `api`, `koppeling` (`KOPPELNET`) en `intern` in `compose.dev.yml` en `docker-compose.yml`; de uitrol op de server hoort bij M3-11.
**Verschil met ADR-012:** daar krijgt `planner_api` ook rechten op activiteiten en keuzelijsten. Die komen met milestone 4.

### M3-03 Vakanties van de rijksoverheid (#91)

**Label:** `feature` · **Aegis:** ja (externe invoer)
**Story:** Als bewerker wil ik dat de planner de schoolvakanties van regio midden zelf leest, zodat ik ze niet hoef in te typen.
**ADR's:** 017 (`ADR-017-externe-kalenderbronnen.md`), 012 (`ADR-012-integratiecontainer-wordpress.md`, alleen image en grenzen; V3), 010, 006

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een nepbron met twee schooljaren en daarna 404 | De container leest | Twee aanroepen; vakanties van `midden` en `heel Nederland`; `2027-01-03T22:59:00.000Z` wordt 3 januari; aantallen in `taakrun` |
| 2 | Een vakantie met herkomst `aangepast` of `verwijderd` | Volgende lezing | Ongewijzigd, geteld als overgeslagen |
| 3 | Een rij met `van` na `tot` of een naam boven 100 tekens | Aanroep | Die rij geteld als ongeldig; de rest gaat door |
| 4 | Time-out of 5xx van de bron | Lezing | `site_onbereikbaar`; er verandert niets; `/status` toont de reden |
| 5 | Een herkenbaar nepgeheim in de omgeving van de container | Storing | Niet op `/status` en niet in `taakrun` |
| 6 | De container | Proef | Zonder root, alleen-lezen, volgt geen omleiding |

**Tabellen en rollen:** `vakantie`, `taakrun`, `logregel`; geen scherm.

### M3-04 Ideeën herrekenen na een wijziging van vakanties (#46, met #47)

**Label:** `feature` · **Aegis:** nee
**Story:** Als bewerker wil ik dat een idee met overslaan uit een nieuwe vakantie schuift, zodat ik na een import geen vaste activiteit opnieuw hoef op te slaan.
**ADR's:** 016 (`ADR-016-planregels-en-activiteiten.md`), 017, 007 (`ADR-007-achtergrondtaken.md`)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een idee van een vaste activiteit met overslaan | Wies zet "Testvakantie" over die datum; of een import, gevolgd door de taak `ideeen` | Het idee schuift per week naar een vrije dag: na Wies direct, na een import bij de volgende run |
| 2 | Een idee dat met de hand is gewijzigd, klaar is of in het verleden ligt | Hetzelfde | Blijft staan |
| 3 | Elk van de drie races uit #47 | Tegelijk | Een melding of 409, of het slaagt; nooit 500; een test per race |

**Ontwerp:** ADR-016 v1.12.0, "Herrekenen na een vakantie" en "Eén slot voor ideeën": `web` herrekent direct, de taak `ideeen` na een import, zonder te verwijderen; `planner_api` en `planner_taken` krijgen geen nieuwe rechten.

### M3-05 Evenementen van Uit Dordrecht (#92)

**Label:** `feature` · **Aegis:** ja (externe invoer)
**Story:** Als bewerker wil ik dat festivals, braderieën en dorpsfeesten vanzelf binnenkomen, zodat W1 een botsing met de open dag toont.
**ADR's:** 017, 012 (testopstelling; V3), 010

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | `testopstelling/wordpress/` | Eén commando | The Events Calendar op een vaste versie, alleen op 127.0.0.1, met nepgegevens |
| 2 | Een nepevenement in `festival` en `dorpsfeest` | Lezing | Eén keer doorgestuurd met `bron_sleutel` `uitdordrecht:<bron_id>`, telt als zeker |
| 3 | `LEES_INTERVAL` 60 | Container start | Interval wordt 10080; de eerste lezing volgt na een week |
| 4 | Een categorie zonder evenementen | Lezing | Geen storing, niets verandert |
| 5 | Een evenement met herkomst `aangepast` | Lezing | Overgeslagen |

**Tabellen en rollen:** `evenement`, `taakrun`.

### M3-06 Andere datum (#93)

**Label:** `feature` · **Aegis:** nee
**Story:** Als bewerker wil ik bij een idee drie andere datums met een reden zien, zodat ik snel een datum zonder botsing kies.
**ADR's:** 016, 002 (`ADR-002-frontend.md`), 015

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een idee in een lang weekend | **Andere datum** | Drie voorstellen binnen zes weken, zonder vakantie, lang weekend of waarschuwing, in de volgorde van ADR-016, elk met reden |
| 2 | Een cursus | **Andere datum** | Voorstellen voor de begindatum; de voorwaarden gelden voor alle vier lessen |
| 3 | Minder dan drie kandidaten | **Andere datum** | Wat er is, met uitleg |
| 4 | Wies kiest een eigen datum | Opslaan | Waarschuwingen verschijnen; het idee is beschermd |
| 5 | Een `relatief` hangt van deze activiteit af | Een datum kiezen | Het formulier vraagt of haar ideeën meeschuiven, volgens "Meeschuiven bij `relatief`" in ADR-016 v1.12.0 (V5) |
| 6 | Kees | **Andere datum** | 403 |

**Tabellen en rollen:** `activiteit`, `logregel`; bewerker en beheerder. Unittests in `planregels` voor elk jaar in de kalender.

### M3-07 Dit jaar niet en toch plannen (#94)

**Label:** `feature` · **Aegis:** nee
**Story:** Als bewerker wil ik een idee voor dit jaar laten vallen en later terughalen, zodat de kalender toont wat we echt overwegen.
**ADR's:** 016, 015, 006 (`ADR-006-log-en-opschonen.md`)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een idee van een vaste activiteit | **Dit jaar niet** met reden | Weg uit de kalender; grijs in de lijst met mogelijkheden met wie, wanneer en reden; logregel |
| 2 | Het jaar erna | Taak `ideeen` | Een nieuw idee |
| 3 | Oude datum nog vrij | **Toch plannen** | Idee terug op de oude datum |
| 4 | Oude datum niet meer vrij | **Toch plannen** | Idee op het eerste voorstel van M3-06 |
| 5 | Kees | Lijst openen; **Toch plannen** | 200; 403 |

"Vrij" leest apex als: voldoet aan de voorwaarden van een voorstel uit M3-06.
**Tabellen en rollen:** `activiteit` met drie nieuwe kolommen (`niet_dit_jaar_op`, `_door`, `_reden`), `logregel`; de opschoning maakt wie en reden na 5 jaar leeg (ADR-016 v1.12.0, ADR-006 v1.5.0). Raakt `herreken`: een idee met dit jaar niet telt als beschermd.

### M3-08 Waarschuwing tijdens het invullen (#95)

**Label:** `feature` · **Aegis:** nee
**Story:** Als bewerker wil ik een waarschuwing zien zodra ik datum of tijd invul, zodat ik niet eerst hoef te verzenden.
**ADR's:** 002, 016, 013

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Wies wijzigt de datum | `waarschuwing.js` vraagt `GET /activiteiten/waarschuwingen` op | Tekst in een veld met `role="status"`, gelijk aan die na verzenden |
| 2 | Script uit | Verzenden | Waarschuwingen zoals nu |
| 3 | Onbekende soort, ongeldige datum of getal boven 2^63 | Aanroep | 400 of 422, geen 500 |
| 4 | Kees | Aanroep | 403 |
| 5 | CSP met `script-src 'self'` | E2E | Geen CSP-fout, geen inline script |

**Tabellen en rollen:** leest alleen; route in `BEWERKER_TOEGESTAAN`.

### M3-09 Dashboard (#96)

**Label:** `feature` · **Aegis:** nee
**Story:** Als kijker of bewerker wil ik op één pagina zien wat aandacht vraagt, zodat ik niet de hele kalender doorloop.
**ADR's:** 002, 015, 016 ("Dashboard", v1.12.0). Het dashboard is de startpagina `/`.

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Kees | Dashboard openen | Ideeën in de komende 8 weken; activiteiten met een waarschuwing in de komende 6 maanden, met code en tekst; aantallen per status per maand |
| 2 | Een wekelijkse tocht | Dashboard | Staat er niet op |
| 3 | Elke rol | Openen | 200; Kees ziet geen wijzigknop |

**Tabellen en rollen:** leest alleen; alle rollen.

### M3-10 Beoordeling van tokens en API door een mens (#97)

**Label:** `taak` · **Aegis:** nee (de stakeholder beoordeelt)
**Story:** Als stakeholder wil ik tokens en API zelf nalopen, zodat de API niet live gaat op alleen agentreviews.
**ADR's:** 005, 013; besluit 2 in §6 van milestone 2

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | De code na M3-05 | De regie zet checklist en route in `documentatie/beheer/` | Elke stap werkt met de huidige code |
| 2 | De route | De stakeholder loopt hem lokaal na | De uitkomst staat in het issue |
| 3 | Een bevinding | Vastleggen | Eigen issue met ernstlabel; `ernst:hoog` opgelost vóór M3-11 |

### M3-11 Uitrol van `api` en de kalenderbronnen (#98)

**Label:** `taak` · **Aegis:** ja (Traefik, tokens op de server)
**Story:** Als beheerder wil ik `api` en de twee integratiecontainers installeren volgens de beheerdocumentatie, zodat vakanties en evenementen live binnenkomen.
**ADR's:** 013, 009, 017, 005, 010

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Akkoord van de stakeholder (V6) | `koppeling` en `intern` op de gedeelde Traefik | Botenloodsbeheer blijft bereikbaar; de proeven voor `api` en `intern` slagen |
| 2 | Twee tokens met de CLI op de server | Containers starten | `/status` toont per bron een geslaagde lezing |
| 3 | Het integratie-image | Vóór de uitrol | Imagescan zonder bekende hoge kwetsbaarheid, of een waiver met einddatum |
| 4 | De beheerdocumentatie | Token vervangen en intrekken | Werkt zoals beschreven |

## 4. Afhankelijkheden en parallel werk

| Story | Hangt af van | Kan parallel met |
|-------|--------------|------------------|
| M3-01 | V2 | M3-06 |
| M3-02 | M3-01 | M3-06 |
| M3-03 | M3-02, V3 | M3-07 |
| M3-04 | M3-03 | M3-08 |
| M3-05 | M3-02, V3 | M3-08 |
| M3-06 | V5 voor criterium 5 | M3-01, M3-02 |
| M3-07 | M3-06 | M3-03 |
| M3-08 | geen | M3-04, M3-05 |
| M3-09 | V4, M3-07 | M3-10 |
| M3-10 | M3-01 tot en met M3-05, #59 | M3-09 |
| M3-11 | M3-10, #11 gesloten, V6 | geen |

Elke story raakt `app/rollen.py` en de keten van migraties. Bouwen twee lijnen tegelijk, dan legt de regie de volgorde van de migraties vooraf vast. M3-04 en M3-06 raken allebei `app/domein/ideeen.py` en gaan na elkaar.

## 5. Buiten de milestone

| Onderdeel | Reden | Milestone |
|-----------|-------|-----------|
| Lezen van dajaks.nl en keuzelijsten (ADR-012) | ADR-012 is voor dat deel nog Voorstel; testvolgorde met akkoord per stap | 4 |
| Concepten naar WordPress en **Klaar voor de site** | Volgt op een geslaagde lezing en de proeven P1 tot en met P4 | 4 |
| Standaardkeuzes, veld organisator met opschoonstap, #48 | De keuzelijsten komen met het lezen van de site | 4 |
| Eenmalige import van de planning (ADR-016) | Draait na de eerste geslaagde lezing | 4 |
| Statuswaarschuwingen voor concepten; lessen met `wp_id` op het dashboard | Horen bij de concepten | 4 |
| Persoonlijke tokens, e-boekhouden, mail, ongedaan maken, CSV | Besluiten van de stakeholder: niet in v1 | geen |

## 6. Bestaande issues zonder milestone

| Issue | Besluit | Reden |
|-------|----------|-------|
| #85 Test faalt in de volledige suite | Mee, als eerste | M3 bouwt in twee lijnen; een onbetrouwbare suite kost dan meer |
| #62 Meldingspagina wijst naar inloggen | Mee | Nieuwe schermen geven nieuwe 403's |
| #61 Vergrendeling niet zichtbaar | Mee | Apex kiest: "vergrendeld" tonen op Accounts, met de uitleg dat herstellen haar opheft, ook in de handleiding |
| #60 Pad `/herstel` bestaat niet | Gesloten na correctie | ADR-013 v1.4.0 en backlog M2 v0.5.1: het pad bestaat niet, rem en masker dekken het vooraf |
| #59 Meldroute en alerts | Mee, vóór M3-10 | Met een live API weegt een werkende meldroute zwaarder; de instelling zet de stakeholder aan |
| #58 Id boven 2^31 geeft 500 | Mee | Klein |
| #48 Leesrecht `planner_taken` | Later, milestone 4 | Hoort bij de migratie van de organisator |
| #47 Races rond vaste activiteiten | Mee in M3-04 | Herrekenen na een import maakt de race waarschijnlijker |
| #46 Herrekenen na vakanties | Mee als M3-04 | De vakantie-import maakt het dringend |
| #38 Gelijktijdige uitnodiging | Mee | Klein |

## 7. Open vragen voor de stakeholder

| # | Vraag | Aanbeveling apex | Blokkeerde |
|---|-------|------------------|-----------|
| V1 | Koppelingen verdelen over twee milestones: M3 API, tokens, kalenderbronnen en planfuncties; M4 WordPress? | Ja. De kalenderbronnen lezen openbare gegevens zonder account; WordPress vraagt een proefconcept op dajaks.nl en akkoord per stap. Zo gaat elk deel apart live | Ja, de omvang |
| V2 | ADR-005 vaststellen? | Ja, nu ongewijzigd | Ja, M3-01 en verder |
| V3 | ADR-012 vaststellen? | Nog niet. Stel nu alleen vast wat ADR-017 overneemt: eigen image zonder applicatiecode, de grenzen en de testopstelling. De rest bij de start van M4 | Ja, M3-03 en M3-05 |
| V4 | Wat toont het dashboard? | Ideeën in de komende 8 weken, activiteiten met een waarschuwing in de komende 6 maanden, aantallen per status per maand | Ja, M3-09 |
| V5 | Hoe schuiven afhankelijke ideeën mee? ADR-016 rekent `relatief` vanaf de berekende datum, niet vanaf het idee | Ideeën van hetzelfde jaar schuiven evenveel dagen mee en tellen als wijziging met de hand: beschermd, met W6 | Ja, M3-06 criterium 5 |
| V6 | Netwerk `koppeling` en entrypoint `intern` op de gedeelde Traefik, ook gebruikt door botenloodsbeheer | Akkoord, met de proeven van botenloodsbeheer direct na de herstart | Ja, M3-11 |
| V7 | Release 0.3.0 (kalender als maandraster, #82 en #84) los uitbrengen? | Ja, na het sluiten van #11, vóór M3 | Nee |

**Besluit van de stakeholder, 2026-12-28:** alle aanbevelingen overgenomen, ook het voorstel per issue in §6 en de keuze van apex bij #61.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v0.1.0 | 2026-12-28 | Eerste voorstel |
| v0.2.0 | 2026-12-28 | Afgestemd: alle aanbevelingen V1 tot en met V7 en het voorstel per issue overgenomen; ADR-005 vastgesteld, ADR-012 deels |
| v0.2.1 | 2026-12-28 | Ontwerppunten van foundation verwerkt (ADR-016 v1.12.0): M3-04 criterium 1 met het moment van herrekenen, verwijzingen bij M3-06, M3-07 en M3-09 |
| v0.2.3 | 2026-12-28 | M3-02: rechten van `planner_api` alleen voor wat de API nu gebruikt, compose in beide bestanden (besluit regie, #90) |
| v0.2.2 | 2026-12-28 | M3-01 criterium 5: binnen 31 dagen, zoals ADR-005 en ADR-010 (bouw #89) |
