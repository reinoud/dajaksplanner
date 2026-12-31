# Backlog milestone 4: koppeling met WordPress

**Project:** Dajaks jaarplanner
**Versie:** v0.2.1
**Datum:** 2026-12-30
**Opgesteld door:** apex
**Status:** afgestemd op 2026-12-30

## 1. Doel en definition of done

Milestone 4 laat de planner dajaks.nl lezen en concepten klaarzetten in The Events Calendar. Een bewerker ziet dan wat al op de site staat, en een beheerder hoeft een klare activiteit niet meer met de hand over te typen. Publiceren blijft in WordPress. De milestone volgt de testvolgorde van ADR-012: lokale WordPress, alleen lezen op dajaks.nl, één proefconcept, en pas dan de knop voor beheerders.

De milestone is af als:

- [ ] M4-01 tot en met M4-12 gemerged of uitgevoerd zijn, en elk issue met "mee" uit §6 ook, elk gesloten met commit, test en bewijs;
- [ ] de volledige suite slaagt, met het aantal overgeslagen tests genoemd; E2E met Playwright, happy en unhappy flow, voor elk nieuw scherm;
- [ ] de test op `app/api/openapi.yaml` de nieuwe routes van ADR-012 dekt;
- [ ] de test op `app.url_map` voor elke nieuwe route 403 geeft als kijker en bewerker, behalve voor de bewust geopende routes (ADR-015);
- [ ] een test aantoont dat de integratiecontainer geen schrijfaanroep naar WordPress kent behalve het aanmaken van een concept (overlay §5);
- [ ] aegis de statische analyse heeft gedaan en de stakeholder de koppeling heeft beoordeeld, zonder open bevinding met `ernst:hoog`;
- [ ] `/status` op de server een geslaagde lezing van dajaks.nl toont, het proefconcept is gemaakt en verwijderd, en `CONCEPTEN_INGESCHAKELD=aan` staat, elk na akkoord van de stakeholder;
- [ ] `README.md`, `CHANGELOG.md` en `documentatie/` bijgewerkt zijn, met het WordPress-account en het applicatiewachtwoord in `documentatie/beheer/`.

## 2. Uitgangspunten

- Rollen volgens ADR-015: beheerder Bram, bewerker Wies, kijker Kees. Omvang volgens overlay §3.
- ADR-012 is leidend. Vastgesteld zijn het image, de grenzen en de testopstelling (M3, V3); de rest volgt uit de besluiten in §7 (2026-12-30). Foundation werkt ADR-012 daarop bij.
- Een verschil tussen ADR-012 en de backlog van M3 vond apex niet. Wat M3 in §5 naar hier schoof, staat in M4-02 tot en met M4-08.
- Al gebouwd: `api` met robottokens en de rechten `site:importeren` en `concepten:verwerken` (ADR-005), het integratie-image met `BRON`, de grenzen, `taakrun`, `/status` en `testopstelling/wordpress/` met The Events Calendar.
- Niet gebouwd: de routes `/api/v1/site/...`, de keuzelijsten, `wp_id`, de organisator, de opdrachten, de pagina **Klaar voor de site**, `BRON=wordpress` en de rechten van `planner_api` op activiteiten en keuzelijsten.
- Het contract tussen `api` en de container is de tabel "Aanroepen naar de planner" in ADR-012; twee lijnen bouwen daartegen.
- Testdata is verzonnen, zoals "Proefles vlakwater", categorie `testcategorie`, organisator "Testorganisator A" en account `planner-test`.

## 3. Stories in bouwvolgorde

Twee lijnen: de planner (M4-02, M4-04 tot en met M4-06, M4-08) en de container (M4-03, M4-07). M4-01 gaat voor, M4-09 tot en met M4-12 sluiten af. Het issuenummer staat achter het ID (milestone M4 WordPress in GitHub).

### M4-01 (#159) Proeven op de lokale WordPress

**Label:** `taak` · **Aegis:** nee
**Story:** Als beheerder wil ik dat P1 tot en met P4 op de lokale WordPress slagen, zodat het ontwerp van de concepten vaststaat vóór de bouw.
**Bron:** ADR-012 (Proeven, Testopstelling)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | `testopstelling/wordpress/` met account `planner-test` (Medewerker) en een applicatiewachtwoord | P1 | Concept met categorie, tag, locatie en organisator; publiceren geweigerd |
| 2 | Een concept met slug `planner-0123456789abcdef` | P2, P3 | Slug blijft staan; het account vindt het concept op slug |
| 3 | Een redacteur publiceert het concept | P4 | Lezen zonder inlog vindt het met hetzelfde `wp_id` |
| 4 | Een proef faalt | Vastleggen | De uitkomst en het alternatief uit ADR-012 gaan naar de stakeholder vóór M4-06 en M4-07 |

De proeven draaien met een script in de testopstelling, zodat ze bij een nieuwe versie van The Events Calendar opnieuw kunnen.

### M4-02 (#160) Site lezen: de kant van de planner

**Label:** `feature` · **Aegis:** ja (API, externe invoer)
**Story:** Als bewerker wil ik de activiteiten van dajaks.nl in de planner zien, zodat ik weet wat er al op de site staat.
**Bron:** ADR-012 (Aanroepen, Lezen), ADR-016, ADR-010; M3 §5

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Token met `site:importeren` | `PUT /api/v1/site/activiteiten` | Bekend `wp_id` bijgewerkt, onbekend nieuw met status op de site; keuzelijsten bijgewerkt; aantallen in `taakrun` |
| 2 | Alleen categorie `clubtochten` | Lezing | Wekelijkse tocht, niet in kalender en dashboard |
| 3 | Een gelezen activiteit ontbreekt | Lezing | `van_site_weg_op` gevuld; activiteit blijft |
| 4 | Minder dan de helft van de bekende | Lezing | Niets verandert; 409; run `veiligheidsgrens` |
| 5 | Body boven 2 MB; niveau 4 | Aanroep | 413; 422; nooit 500 |
| 6 | Bram vraagt een lezing aan | `GET /api/v1/site/leesverzoek` | `true`, daarna `false` |

**Tabellen en rollen:** `activiteit` met `wp_id` en `van_site_weg_op`, vier keuzelijsten; `planner_api` schrijft die.

### M4-03 (#161) Site lezen: de container

**Label:** `feature` · **Aegis:** ja (externe invoer)
**Story:** Als beheerder wil ik dat `integratie-wordpress` de gepubliceerde evenementen en keuzelijsten leest, zodat de planner bijblijft zonder account op de site.
**Bron:** ADR-012 (Lezen, Grenzen), ADR-009, ADR-017 (zelfde image)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Nepevenementen in de lokale WordPress over drie jaar | Lezing | Venster 1 januari vorig jaar tot 18 maanden vooruit; titel en omschrijving HTML-gedecodeerd, kano-tekens als niveau |
| 2 | Een categorie zonder evenementen | Lezing | Toch in de keuzelijst (`hide_empty=0`) |
| 3 | Geen evenementen; time-out; 403 | Lezing | `site_leeg`, `site_onbereikbaar` of `site_geweigerd` via `lezen-mislukt`; niets doorgestuurd |
| 4 | Een omleiding naar een ander adres | Lezing | Niet gevolgd |
| 5 | Geen `WP_GEBRUIKER` | Start | Alleen lezen, geen wachtwoord nodig |

**Tabellen en rollen:** geen; alleen de API.

### M4-04 (#162) Keuzes voor WordPress bij een activiteit

**Label:** `feature` · **Aegis:** nee
**Story:** Als bewerker wil ik categorieën, tags, locatie en organisator kiezen, met standaardkeuzes uit de vaste activiteit, zodat een concept compleet in WordPress komt.
**Bron:** ADR-016 (vaste activiteit, standaardcategorie `opleidingen`), ADR-006 (organisator), #48; M3 §5

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een vaste activiteit met standaardkeuzes | De taak `ideeen` maakt een idee | Het idee krijgt die keuzes |
| 2 | Wies | Keuzes van een idee wijzigen | Alleen waarden uit de keuzelijsten; logregel zonder naam van de organisator |
| 3 | Een activiteit met einddatum meer dan 5 jaar geleden | Opschoning | Organisator leeg |
| 4 | De migratie | Test als `planner_taken`, ook na een downgrade | Geen leesrecht op de organisator (#48) |
| 5 | Kees | Wijzigen | 403 |

**Tabellen en rollen:** `vaste_activiteit` en `activiteit` met keuzes; hangt af van V3 en V4.

### M4-05 (#163) Eenmalige import van de planning

**Label:** `feature` · **Aegis:** nee
**Story:** Als beheerder wil ik de bestaande planning één keer importeren, zodat bewerkers niet alles opnieuw invoeren.
**Bron:** ADR-016 (Eenmalige import); M3 §5

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een verzonnen JSON-bestand met records idee en klaar | `flask planning importeren <bestand>` na een geslaagde lezing | Alleen ideeën worden activiteiten; categorie, locatie en organisator gekoppeld op naam, onbekend blijft leeg |
| 2 | Nog geen geslaagde lezing | Import | Geweigerd met uitleg |
| 3 | Een tweede import | Import | Geweigerd |
| 4 | Elke import | Afloop | Eén logregel `planning.geimporteerd` met aantallen, zonder inhoud |

Het echte bestand komt nooit in de repository; de import op de server hoort bij M4-11.

### M4-06 (#164) Klaar voor de site en opdrachten

**Label:** `feature` · **Aegis:** ja (API, rechten)
**Story:** Als beheerder wil ik klare activiteiten kiezen en als concept laten klaarzetten, zodat ze zonder overtypen in WordPress komen.
**Bron:** ADR-012 (Concepten, Concept dat blijft liggen), ADR-016 (statussen), ADR-015, ADR-009

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | `CONCEPTEN_INGESCHAKELD=aan`, een cursus en een thema-avond met status klaar | Bram kiest beide | Vijf opdrachten met een kenmerk van 16 hexadecimale tekens; status concept |
| 2 | Dezelfde activiteit | Nog eens kiezen | Geen tweede opdracht |
| 3 | `GET /api/v1/site/concepten`, daarna een resultaat `gelukt` | Aanroep | Alleen open opdrachten, keuzes als `wp_id`; `wp_id` bewaard |
| 4 | Een mislukte opdracht; een concept na 30 dagen | Bram opent opnieuw; zet terug op klaar | Zelfde kenmerk |
| 5 | Knop uit; Wies of Kees | Pagina of route | Knop weg; 403 |

### M4-07 (#165) Concepten maken: de container

**Label:** `feature` · **Aegis:** ja (WordPress-wachtwoord, externe invoer)
**Story:** Als beheerder wil ik dat de container elke open opdracht één keer als concept aanmaakt, zodat er nooit een dubbel concept ontstaat.
**Bron:** ADR-012 (Concepten, stappen 1 tot en met 4, Grenzen); overlay §5

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een open opdracht | Ronde | `POST` met `status: draft`, slug `planner-<kenmerk>`, HTML-gecodeerde titel, kano-tekens; `gelukt` met `wp_id` |
| 2 | Een les 2 van een cursus | Ronde | Titel met "les 2 van 4" |
| 3 | Time-out of 5xx na het verzenden | Volgende ronde | Vindt het concept op slug; geen tweede |
| 4 | Een 4xx | Ronde | `mislukt`; de ronde stopt |
| 5 | De code van de container | Test | Geen schrijfaanroep behalve het aanmaken; geen wachtwoord in log of `taakrun` |

Alle proeven tegen de lokale WordPress.

### M4-08 (#166) Status en dashboard voor concepten

**Label:** `feature` · **Aegis:** nee
**Story:** Als beheerder wil ik op `/status` zien of concepten aankomen, zodat een vastgelopen opdracht opvalt.
**Bron:** ADR-010, ADR-012 (Gevolgen), ADR-016 (Dashboard); M3 §5

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een opdracht 11 minuten open; een mislukte; een onzekere | `/status` | Waarschuwing per soort |
| 2 | Een activiteit 31 dagen op concept | `/status` | Waarschuwing |
| 3 | `CONCEPTEN_INGESCHAKELD` | `/status` | Stand zichtbaar |
| 4 | Een cursus met twee lessen met `wp_id` | Dashboard | "2 van 4 lessen op de site" |

### M4-09 (#167) Statische analyse door aegis

**Label:** `taak` · **Aegis:** ja
**Story:** Als stakeholder wil ik een statische analyse van de koppeling vóór de eerste stap op dajaks.nl, zodat een fout niet eerst live opvalt.
**Bron:** overlay §7

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | De code na M4-08 | Aegis analyseert | Rapport in `werk/review/` |
| 2 | Een bevinding | Vastleggen | Eigen issue met ernstlabel; `ernst:hoog` en `ernst:middel` opgelost vóór M4-11 |

### M4-10 (#168) Beoordeling van de koppeling door een mens

**Label:** `taak` · **Aegis:** nee (de stakeholder beoordeelt)
**Story:** Als stakeholder wil ik account, wachtwoord en conceptstroom zelf nalopen, zodat de koppeling niet live gaat op alleen agentreviews.
**Bron:** overlay §7, ADR-012, M3-10

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | De code na M4-09 | De regie zet checklist en route in `documentatie/beheer/` | Elke stap werkt met de lokale WordPress |
| 2 | De route | De stakeholder loopt hem na | Uitkomst in het issue, overgeslagen stappen genoemd |
| 3 | Een bevinding | Vastleggen | Eigen issue; `ernst:hoog` opgelost vóór M4-11 |

### M4-11 (#169) Uitrol: alleen lezen op dajaks.nl en import

**Label:** `taak` · **Aegis:** ja (token, server)
**Story:** Als beheerder wil ik `integratie-wordpress` alleen lezend op de server, zodat de planner de site kent vóór er iets naar de site gaat.
**Bron:** ADR-012 (testvolgorde), ADR-016 (Eenmalige import), ADR-009

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Akkoord van de stakeholder op het draaiboek; serverstand vooraf gevraagd | Release en uitrol, `WP_GEBRUIKER` leeg, knop uit | `/status` toont een geslaagde lezing van dajaks.nl |
| 2 | Akkoord van de stakeholder | Eenmalige import op de server | Logregel met aantallen; bestand daarna weg van de server |
| 3 | Het integratie-image | Vóór de uitrol | Imagescan zonder bekende hoge kwetsbaarheid, of een waiver met einddatum |

### M4-12 (#170) Proefconcept en knop aan

**Label:** `taak` · **Aegis:** ja (WordPress-wachtwoord)
**Story:** Als beheerder wil ik één proefconcept op dajaks.nl en daarna de knop, zodat de eerste echte opdracht een bekende uitkomst heeft.
**Bron:** ADR-012 (Proeven, testvolgorde), ADR-009

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Akkoord van de stakeholder; back-up van de site gemaakt (V8) | Account Medewerker en applicatiewachtwoord in `secrets/wp_app_wachtwoord` | Container start; wachtwoord niet in log of `/status` |
| 2 | Eén proefactiviteit "Proefles vlakwater" (V6) | Ronde | Eén concept, `wp_id` bewaard; het proefconcept gaat pas na rij 3 weg |
| 3 | Het proefconcept bestaat (rij 2), akkoord van de stakeholder | Één eenmalige container, alleen `GET`, met een eenmalige aanroep van alleen `concepten._zoek` (volgt met M4-12), zoekt op het kenmerk van de proef (stap 1, #206) | `gelukt` met hetzelfde `wp_id`; geen tweede concept in WordPress |
| 4 | Akkoord van de stakeholder | `CONCEPTEN_INGESCHAKELD=aan` | Knop zichtbaar voor Bram |

## 4. Afhankelijkheden en parallel werk

| Story | Hangt af van | Kan parallel met |
|-------|--------------|------------------|
| M4-01 | geen | M4-03 |
| M4-02 | V1, V2, V5 | M4-03 |
| M4-03 | V1 | M4-02, M4-04 |
| M4-04 | M4-02, V3, V4 | M4-03, M4-07 |
| M4-05 | M4-04 | M4-07 |
| M4-06 | M4-01, M4-04, V6, V7 | M4-07 |
| M4-07 | M4-01, M4-03 | M4-04 tot en met M4-06 |
| M4-08 | M4-06 | M4-07 |
| M4-09 | M4-01 tot en met M4-08 | geen |
| M4-10 | M4-09 | geen |
| M4-11 | M4-10, V8, V9 | geen |
| M4-12 | M4-11, V6, V8 | geen |

M4-02, M4-04 en M4-06 raken `activiteit`, `app/rollen.py` en de keten van migraties en gaan na elkaar. De regie legt bij twee lijnen de volgorde van de migraties vooraf vast. M4-04 bevat de migratie van de organisator, dus #48 hoort daar.

## 5. Buiten de milestone

| Onderdeel | Reden | Status |
|-----------|-------|--------|
| #145 Niet-interne netwerken | Statische analyse na M3 | Al opgelost of in bouw |
| #146 Log bij 401, 403, 422 | Statische analyse na M3; raakt het image van M4-03 | Al opgelost of in bouw |
| #147 Wekelijkse imagescan | Statische analyse na M3 | Al opgelost of in bouw |
| #105 Intrekking terugdraaien | Restrisico; heroverwegen als `planner_web` het INSERT-recht kwijtraakt, dat gebeurt in M4 niet | Blijft open |
| #118 Venster per schooljaar | Raakt ADR-017 en de vakantie-import, niet WordPress | Blijft restrisico |
| Concepten bijwerken of verwijderen, plugin in WordPress | Afgewezen in ADR-012 | Geen |
| Persoonlijke tokens, e-boekhouden, mail, ongedaan maken, CSV | Besluiten van de stakeholder: niet in v1 | Geen |

## 6. Bestaande issues zonder milestone

| Issue | Voorstel | Reden |
|-------|----------|-------|
| #48 Leesrecht `planner_taken` | Mee in M4-04 (staat al in M4) | Hoort bij de migratie van de organisator |
| #103 Test zoekt "Oud" in de hele pagina | Mee, als eerste | Klein; bij bouw in twee lijnen kost een vals rode suite meer (les van #85) |
| #105, #118 | Buiten, zie §5 | |
| #145, #146, #147 | Buiten, al in bouw | |

## 7. Open vragen voor de stakeholder

Besluit van de stakeholder op 2026-12-30: alle voorkeuren van apex zijn overgenomen. De kolom Besluit legt dat per vraag vast.

| # | Vraag | Voorkeur apex en gevolgen | Blokkeert | Besluit |
|---|-------|---------------------------|-----------|---------|
| V1 | ADR-012 nu verder vaststellen? | Nu de delen Aanroepen en Lezen; Concepten na M4-01. Faalt een proef, dan wijzigt alleen het deel Concepten | Ja, M4-02 en M4-03 | Voorkeur overgenomen |
| V2 | Niveau: de planner bewaart vrije tekst (100 tekens), ADR-012 een getal 0 tot 3 als kano-tekens. Welke wordt het? | Getal 0 tot 3, met een keuzelijst in het formulier. Bestaande tekst die een cijfer is, gaat over; de rest wordt 0, geteld in de migratie | Ja, M4-02 | Voorkeur overgenomen; de rest gaat wel achter de beschrijving (F1) |
| V3 | Wat zijn de standaardkeuzes van een vaste activiteit, en mag een bewerker ze per activiteit wijzigen? | Categorieën, tags, locatie en organisator; het idee neemt ze over; de bewerker wijzigt ze tot klaar | Ja, M4-04 | Voorkeur overgenomen |
| V4 | Organisator bewaren als `wp_id` uit de keuzelijst of als naam? | `wp_id`; de opschoning maakt hem na 5 jaar leeg. De keuzelijst komt van de openbare site, dus de naam staat daar al | Ja, M4-04 | Voorkeur overgenomen |
| V5 | Welke commissie en soort krijgt een activiteit die alleen op de site staat? | Soort `overig`, commissie leeg, getoond als "van de site". Ze telt mee in de waarschuwingen | Ja, M4-02 | Voorkeur overgenomen |
| V6 | Hoe ontstaat het ene proefconcept terwijl de knop uit staat? | Een CLI-opdracht in `web` die één opdracht maakt voor één activiteit, met logregel. De knop tijdelijk aanzetten kan meer opdrachten opleveren | Ja, M4-06 en M4-12 | Voorkeur overgenomen |
| V7 | Waar staan leesverzoek, opnieuw openen en terugzetten op klaar? | Leesverzoek en opdrachten op **Klaar voor de site**; terugzetten op de pagina van de activiteit | Ja, M4-06 | Voorkeur overgenomen |
| V8 | Wie maakt de back-up van dajaks.nl, het account Medewerker, en wie verwijdert het proefconcept? | De stakeholder via het sitebeheer, met bewijs in het issue van M4-12 | Nee, alleen M4-11 en M4-12 | Voorkeur overgenomen |
| V9 | Eén release voor de hele milestone? | Ja: lezen live met `WP_GEBRUIKER` leeg; proefconcept en knop daarna via de configuratie, zonder nieuwe release | Nee | Voorkeur overgenomen |
| V10 | ADR-012 staat 5000 activiteiten toe, maar 413 boven 2 MB; 5000 met een lange beschrijving passen niet | Grens van 2 MB houden en in M4-02 meten met de testopstelling; foundation stemt het aantal daarop af | Nee | Voorkeur overgenomen |
| F1 | Niveautekst die geen cijfer van 0 tot 3 is (V2): verloren laten gaan of bewaren? (open punt van foundation) | Bewaren | Ja, M4-02 | Als regel `Niveau: <oude tekst>` achter de beschrijving (ADR-016 v1.17.0) |

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v0.1.0 | 2026-12-29 | Eerste voorstel |
| v0.2.0 | 2026-12-30 | Afgestemd: alle voorkeuren V1 tot en met V10 overgenomen; F1 van foundation beantwoord; issues #159 tot en met #170 |
| v0.2.1 | 2026-12-31 | M4-12: rij voor de toets van stap 1 op dajaks.nl (#206, AEG-M4-01); de knop is rij 4 |
