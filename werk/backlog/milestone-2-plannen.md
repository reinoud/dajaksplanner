# Backlog milestone 2: plannen en livegang

**Project:** Dajaks jaarplanner
**Versie:** v0.5.1
**Datum:** 2026-12-24
**Opgesteld door:** apex
**Status:** afgestemd met de stakeholder op 2026-12-24; issues in GitHub-milestone M2

## 1. Doel en definition of done

Milestone 2 brengt de planner live met de eerste planfuncties. Een bewerker legt vakanties, feestdagen, evenementen en vaste activiteiten vast. De planner zet de vaste activiteiten 18 maanden vooruit als idee in de kalender, met waarschuwingen. Vóór de uitrol ruimt de regie de restpunten uit milestone 1 op en beoordeelt de stakeholder inloggen en rechten (#31). Koppelingen met WordPress en de kalenderbronnen volgen in milestone 3.

De milestone is af als:

- [ ] M2-01 tot en met M2-11 gemerged zijn op `main`, elk issue gesloten met commit, test en bewijs;
- [ ] de volledige suite slaagt, met het aantal overgeslagen tests genoemd; E2E met Playwright, happy en unhappy flow, voor de nieuwe schermen (overlay §7);
- [ ] de planregels unittests hebben voor elk jaar in de kalender (overlay §7);
- [ ] de test op `app.url_map` voor elke nieuwe route 403 geeft als kijker en bewerker, behalve voor de bewust geopende routes (ADR-015);
- [ ] aegis de statische analyse na de milestone heeft gedaan en de bevindingen in issues staan;
- [ ] de stakeholder de route van #31 heeft nagelopen en geen bevinding met `ernst:hoog` openstaat;
- [ ] de planner na akkoord van de stakeholder draait op `planner.dajaks.nl` en de proeven uit ADR-013 die `web` raken, op de server slagen;
- [ ] `README.md`, `CHANGELOG.md` en `documentatie/` bijgewerkt zijn, met bijwerken en back-ups in `documentatie/beheer/` (overlay §4).

## 2. Uitgangspunten

- Rollen volgens ADR-015: beheerder Bram, bewerker Wies, kijker Kees. Omvang volgens overlay §3: een handvol beheerders, enkele tientallen accounts, een paar honderd activiteiten per jaar.
- ADR-016 en 017 zijn op 2026-12-24 vastgesteld (§6, besluit 1); ADR-012 heeft nog status Voorstel.
- Elke nieuwe tabel krijgt een model in `app/models.py` en een migratie met rechten voor `planner_web`, en voor `planner_taken` waar de worker schrijft. Een test als `planner_web` (fixture `als_rol`) bewijst elk recht.
- Testdata en voorbeelden zijn verzonnen, zoals de activiteit "Proefles vlakwater" of de vakantie "Testvakantie".

## 3. Stories in bouwvolgorde

Bestaande issues houden hun nummer: M2-01 is #27, M2-02 #28, M2-03 #22, M2-04 #19, M2-10 #31, M2-11 #11. De regie maakt na akkoord issues van M2-05 tot en met M2-09.

### M2-01 Bijwerken en kwetsbaarheden controleren (#27)

**Label:** `taak` · **Aegis:** nee
**Story:** Als beheerder wil ik dat vastgepinde pakketten, actions en images bijgewerkt en gecontroleerd worden, zodat een beveiligingsupdate niet blijft liggen.
**ADR's:** 011 (`ADR-011-bibliotheken.md`)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | `.github/dependabot.yml` zoals botenloodsbeheer | Een nieuwere versie van een pakket, action of image op een digest | Dependabot opent na de cooldown van 14 dagen een pull request |
| 2 | Een `uv.lock` met een bekende kwetsbaarheid | De testworkflow draait | De workflow faalt op `uv audit --frozen` |
| 3 | De beheerdocumentatie | Een beheerder hoogt `exclude-newer` op of werkt een image bij | De stappen staan erin en werken |

**Tabellen en rollen:** geen.
**Verschil met het issue:** het issue laat open of de imagescan bij #11 of bij de eerste release komt. Strengste uitleg: de scan draait vóór de uitrol, dus in M2-11 (§6, besluit 4: scan vóór de uitrol).

### M2-02 Rol `planner` zonder superuser (#28)

**Label:** `taak` · **Aegis:** ja (databaserechten)
**Story:** Als beheerder wil ik dat `migrate` geen superuser is, zodat het wachtwoord van de eigenaar niet meer kan dan migreren.
**ADR's:** 009 (`ADR-009-configuratie.md`), 006 (`ADR-006-log-en-opschonen.md`)

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | De productieopbouw | Na `db-init.sh` | `rolsuper`, `rolcreaterole` en `rolcreatedb` van `planner` zijn false |
| 2 | Elke migratie | Upgrade, downgrade, upgrade als `planner` | Slaagt |
| 3 | ADR-009 en de beheerdocumentatie | Lezen | Ze noemen de rol bij het juiste woord |

**Tabellen en rollen:** databaserollen `planner`, `planner_web`, `planner_taken`; geen applicatierol.
**Besluit (§6, 3):** een aparte superuser alleen voor `db-init.sh`; `planner` wordt een gewone eigenaar.

### M2-03 Rol wijzigen bij opnieuw uitnodigen (#22)

**Label:** `taak` · **Aegis:** ja (autorisatie)
**Story:** Als beheerder wil ik dat elke rolwijziging een logregel `gebruiker.rol_gewijzigd` krijgt, zodat één filter alle rolwijzigingen toont.
**ADR's:** 015 (`ADR-015-rollen.md`), 006

Het issue laat apex kiezen. Apex stelde optie (c) voor; besluit stakeholder 2026-12-24: akkoord, opgenomen in ADR-015 v1.3.0. Opnieuw uitnodigen houdt de rol van het account; een andere rol gaat via `POST /gebruikers/<id>/rol`, met recente inlog en de controle op de laatste beheerder. Dat is de strengste optie en hergebruikt de bestaande route. De regie neemt het op in ADR-015.

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Wies, bewerker, zonder inlogmethode na herstel | Bram nodigt haar opnieuw uit met rol kijker | Geweigerd met uitleg; de rol blijft bewerker |
| 2 | Hetzelfde account | Opnieuw uitnodigen met dezelfde rol | Nieuwe link; logregel `gebruiker.uitgenodigd` |
| 3 | Hetzelfde account | Rol wijzigen via de rolroute | Logregel `gebruiker.rol_gewijzigd` met `[oud, nieuw]` |

**Tabellen en rollen:** `gebruiker`, `logregel`; beheerder.

### M2-04 Melding bij een onleesbaar TOTP-geheim (#19)

**Label:** `taak` · **Aegis:** ja (inloggen)
**Story:** Als beheerder wil ik op `/status` zien dat `TOTP_SLEUTEL` niet bij de opgeslagen geheimen past, zodat ik na een fout in de configuratie de oorzaak vind.
**ADR's:** 001 (`ADR-001-inloggen.md`), 010 (`ADR-010-status-en-health.md`)

Kandidaat, aanbevolen om mee te nemen: na de uitrol raakt een verkeerde sleutel alle gebruikers met TOTP, en de beoordeling in #31 kan de melding dan meenemen.

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een geheim dat niet te ontsleutelen is | Inloggen met wachtwoord en TOTP | De gebruiker ziet de gewone foutmelding |
| 2 | Hetzelfde | Bram opent `/status` | Een waarschuwing zonder sleutel, geheim of naam van de gebruiker |
| 3 | Hetzelfde | Vijf mislukte pogingen | Blokkade zoals nu; de melding verandert dat niet |

**Tabellen en rollen:** `gebruiker`, geen nieuwe tabel als de melding uit het ontsleutelen komt (keuze foundation); beheerder.

### M2-05 Planregels als zuivere laag (#32)

**Label:** `feature` · **Aegis:** nee
**Story:** Als bewerker wil ik dat de planner datums volgens vaste regels uitrekent, zodat elk jaar dezelfde activiteiten op een logische dag vallen.
**ADR's:** 016 (`ADR-016-planregels-en-activiteiten.md`), vast te stellen vóór de bouw

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een jaar uit de kalender | Feestdagen berekenen | Nieuwjaarsdag, Pasen, de afgeleide dagen, Koningsdag, Bevrijdingsdag en Kerst kloppen (ADR-016 v1.5.0); lange weekenden volgen eruit |
| 2 | Vorm `maanddag`, "laatste zondag van januari" | Datum per jaar | Juiste datum voor elk jaar in de kalender |
| 3 | Vorm `relatief`, "woensdag na de open dag" | Datum | Eerstvolgende woensdag na de berekende open dag |
| 4 | Vorm `reeks` met overslaan en een datum in een vakantie | Datums | Die datum schuift per week op tot een vrije dag |
| 5 | Een cursus in de variant `woensdag` op een zaterdag | Lessen | Begin op de eerstvolgende woensdag, vier opvolgende weken, geen schuiven |
| 6 | Wekelijkse tocht met periode `zomertijd` | Datums | Alleen in de zomertijd van Europe/Amsterdam |
| 7 | De module `app/planregels/` | Test op imports | Faalt bij Flask, SQLAlchemy of een andere module van de applicatie |

**Tabellen en rollen:** geen; alleen code met bevroren dataclasses.

### M2-06 Vakanties, feestdagen, evenementen en wekelijkse tochten (#33)

**Label:** `feature` · **Aegis:** ja (nieuwe routes, rechtenlijsten)
**Story:** Als bewerker wil ik vakanties, feestdagen en evenementen in de planner aanpassen, zodat de waarschuwingen kloppen zonder koppeling met buiten.
**ADR's:** 016, 017 (`ADR-017-externe-kalenderbronnen.md`, alleen het schema met `herkomst` en `bron_sleutel`), 006, 007 (`ADR-007-achtergrondtaken.md`), 015; ADR-016 en 017 vast te stellen vóór de bouw

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een lege tabel `feestdag` | De worker draait | Feestdagen voor elk jaar tot 18 maanden vooruit, aantallen in `taakrun`; een tweede run voegt niets dubbel toe |
| 2 | Wies | Een vakantie "Testvakantie" van 3 tot 11 juli toevoegen | Opgeslagen met `herkomst` `hand`; logregel in het planningslog |
| 3 | Wies | Een evenement met `van` na `tot` | Geweigerd met uitleg bij het veld |
| 4 | Wies | Een berekende feestdag wijzigen | Opgeslagen; de worker overschrijft hem niet |
| 5 | Bram | Een wekelijkse tocht instellen | Opgeslagen; Wies krijgt op deze route 403 |
| 6 | Kees | Een route die iets wijzigt | 403 |

**Tabellen en rollen:** nieuw `vakantie`, `evenement`, `feestdag`, `wekelijkse_tocht`; `logregel`, `taakrun`. Bewerker: vakanties, feestdagen, evenementen. Beheerder: daarnaast wekelijkse tochten. Kijker: niets wijzigen. `planner_taken` schrijft `feestdag`.

### M2-07 Vaste activiteiten en de taak `ideeen` (#34)

**Label:** `feature` · **Aegis:** ja (nieuwe routes, rechten `planner_taken`)
**Story:** Als bewerker wil ik vaste activiteiten vastleggen, zodat de planner ze elk jaar als idee voorstelt.
**ADR's:** 016, 007, 006, 015; ADR-016 vast te stellen vóór de bouw

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Wies | Een vaste activiteit met vorm, soort, tijden, aantal dagen en overslaan opslaan | Opgeslagen; logregel `vaste_activiteit.gewijzigd` |
| 2 | Een vaste activiteit | De taak `ideeen` draait twee keer | Eén idee per datum tot 18 maanden vooruit; geen dubbel idee (unieke sleutel) |
| 3 | Een idee met een andere datum van Wies, een idee met status klaar en een idee van vorige maand | De vaste activiteit wijzigt | Die drie blijven; de andere ideeën vanaf vandaag worden opnieuw berekend |
| 4 | Vorm `datum` zonder datum voor een jaar | Taak | Geen idee voor dat jaar |
| 5 | Kees | Vaste activiteit opslaan | 403 |
| 6 | Vorm `relatief` na een vaste activiteit waarvan Wies het idee verzette | Taak | Datum volgt de berekende datum van de andere activiteit, niet het verzette idee |
| 7 | Wies | Een vaste activiteit verwijderen | Haar toekomstige ideeën zonder eigen datum gaan mee, een idee met status klaar blijft; hangt een `relatief` van haar af, dan geweigerd met uitleg |

**Tabellen en rollen:** nieuw `vaste_activiteit`, `activiteit` (met status, jaar en volgnummer); `logregel`, `taakrun`. Bewerker en beheerder wijzigen. `planner_taken` schrijft `activiteit`.
**Niet in deze story:** standaardkeuzes voor WordPress (categorie, tags, locatie, organisator); zie §5.

### M2-08 Kalender en activiteiten plannen (#35)

**Label:** `feature` · **Aegis:** ja (nieuwe routes, rechtenlijsten)
**Story:** Als bewerker wil ik ideeën in een kalender zien, een eigen activiteit toevoegen en een idee op klaar zetten, zodat de commissies één overzicht hebben.
**ADR's:** 016, 002 (`ADR-002-frontend.md`), 006, 015; ADR-016 vast te stellen vóór de bouw

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Kees | Kalender openen | 18 maanden op één pagina als maandraster met een lijst per maand, met activiteiten, vakanties, feestdagen, lange weekenden en wekelijkse tochten; status als tekst en kleur |
| 2 | Wies | Een eigen activiteit toevoegen | Status idee; logregel in het planningslog |
| 3 | Wies | Een idee nakijken en op klaar zetten, en terug | Status wisselt; elke wissel een logregel |
| 4 | Een cursus | Kalender | Vier lessen, elk opent dezelfde activiteit |
| 5 | Wies | Een idee met de hand wijzigen, zoals de datum of de beschrijving | Opgeslagen; de taak `ideeen` laat het idee staan |
| 8 | Wies | Een activiteit met status klaar wijzigen | Alleen te lezen; eerst terug naar idee |
| 9 | Wies | Een eigen activiteit met status idee verwijderen | Weg, met een logregel; een idee van een vaste activiteit kan niet weg |
| 6 | Wies of Bram | Planningslog openen, met het filter **Vaste gegevens door bewerkers** | Nieuwste 50, bladeren per 50; Kees krijgt 403 |
| 7 | Kees | Een activiteit wijzigen | 403 |

**Tabellen en rollen:** `activiteit`, `logregel` (nieuwe kolom `actor_rol`); kijker leest, bewerker en beheerder wijzigen. Status concept en op de site bestaan nog niet in de schermen.
**Besluiten (2026-12-24):** ADR-016 v1.8.0, ADR-002 v1.2.0, ADR-006 v1.4.0.

### M2-09 Waarschuwingen W1 tot en met W8 (#36)

**Label:** `feature` · **Aegis:** nee
**Story:** Als bewerker wil ik bij het plannen zien wanneer een datum botst, zodat ik zelf kies of ik hem houd.
**ADR's:** 016, 002; ADR-016 vast te stellen vóór de bouw

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | Een open dag op een dag met een evenement | Opslaan | W1 bij het veld; opslaan gaat door |
| 2 | Een cursus | Toetsen | Elke waarschuwing per les |
| 3 | Een datum na de laatst bekende vakantie | Formulier | W7 |
| 4 | Een activiteit van een hele dag op de dag van een wekelijkse tocht | Formulier | W8 |
| 5 | Elke waarschuwing W1 tot en met W8 | Unittest in `planregels` | Een geval dat hem geeft en een geval dat hem niet geeft |
| 6 | Kalender | Openen | Activiteiten met een waarschuwing zijn herkenbaar met tekst, niet alleen met kleur |

**Besluiten (2026-12-24):** ADR-016 v1.9.0 (W4 van 24 december tot en met 1 januari, W6 ook voor een eigen activiteit).
**Tabellen en rollen:** leest `activiteit`, `vakantie`, `evenement`, `feestdag`, `wekelijkse_tocht`; schrijft niets. Bewerker en beheerder zien de waarschuwing in het formulier, iedereen in de kalender.
**Verschil met ADR-002:** `waarschuwing.js` en `GET /activiteiten/waarschuwingen` horen bij ADR-002. Zonder script werkt alles; daarom komen ze in milestone 3 (§6, besluit 5).

### M2-10 Beoordeling van inloggen en rechten door een mens (#31)

**Label:** `taak` · **Aegis:** nee (de stakeholder beoordeelt)
**Story:** Als stakeholder wil ik inloggen, sessies en rechten zelf nalopen vóór de uitrol, zodat de planner niet live gaat op alleen agentreviews.
**ADR's:** 001, 015, 013 (`ADR-013-traefik.md`); 005 (`ADR-005-tokens.md`) zie hieronder

Besluit van de stakeholder, 2026-12-24: #31 in deze milestone, vóór #11; de stakeholder beoordeelt zelf.

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 1 | De code na M2-09 | De regie zet checklist en route in `documentatie/beheer/` | Elke stap werkt met de huidige code, ook de routes per rol uit M2-06 tot en met M2-08 |
| 2 | De route | De stakeholder loopt hem lokaal na | De uitkomst staat in #31 |
| 3 | Een bevinding | Vastleggen | Eigen issue met ernstlabel; `ernst:hoog` is opgelost vóór M2-11 |

**Tabellen en rollen:** alle; alle drie de rollen.
**Verschil met ADR-005:** het issue noemt robottokens, maar die bestaan nog niet. Strengste uitleg: de route toetst nu inloggen, sessies en rechten, en tokens krijgen een eigen beoordeling door een mens vóór de API live gaat in milestone 3 (§6, besluit 2).

### M2-11 Uitrol achter de gedeelde Traefik (#11)

**Label:** `taak` · **Aegis:** ja (koppen, rem op inloggen, toegangslog)
**Story:** Als beheerder wil ik de planner op `planner.dajaks.nl` installeren volgens de beheerdocumentatie, zodat de vereniging hem kan gaan gebruiken.
**ADR's:** 009, 010, 013, 001; ADR-013 is vastgesteld

De criteria uit #11 blijven. Daarbij:

| # | Gegeven | Wanneer | Dan |
|---|---------|---------|-----|
| 5 | Een toegangslog dat aangaat, in Traefik of Gunicorn | Verzoek naar `/uitnodiging/<code>` of `/herstel/<code>` | Code gemaskeerd (aegis-opmerking in #11). `/herstel` bestaat niet; de proef toetst `/uitnodiging/<code>` (#60) |
| 6 | De productie-images | Vóór de uitrol | Imagescan zonder bekende hoge kwetsbaarheid, of een waiver met einddatum (M2-01) |
| 7 | De beheerdocumentatie | Een beheerder volgt bijwerken en back-up en terugzetten op een schone map | Het werkt, ook het terugzetten |

**Tabellen en rollen:** alle; eerste beheerder via de CLI.
**Verschil met ADR-013:** de ADR beschrijft ook `api`, `intern` en het netwerk `koppeling`. Die komen met milestone 3; deze uitrol zet alleen `voorkant` en `achterkant` op.

## 4. Afhankelijkheden en parallel werk

| Story | Hangt af van | Kan parallel met |
|-------|--------------|------------------|
| M2-01 | geen | M2-02, M2-03, M2-05 |
| M2-02 | besluit 3 (§6) | M2-01, M2-03, M2-05 |
| M2-03 | geen | M2-01, M2-02, M2-05 |
| M2-04 | M2-03 (zelfde `accounts.py`) | M2-05, M2-06 |
| M2-05 | ADR-016 vastgesteld | M2-01 tot en met M2-04 |
| M2-06 | M2-05, M2-02 (migraties als nieuwe eigenaar) | M2-04 |
| M2-07 | M2-06 | geen |
| M2-08 | M2-07 | geen |
| M2-09 | M2-08 | geen |
| M2-10 | M2-03, M2-04, M2-09 | geen |
| M2-11 | M2-01, M2-02, M2-10, akkoord stakeholder | geen |

M2-06 tot en met M2-09 raken dezelfde schermen, rechtenlijsten in `app/rollen.py` en migraties, en gaan daarom na elkaar. M2-03 en M2-04 raken allebei inloggen en accounts. Bouwen M2-02 en M2-06 tegelijk, dan legt de regie vooraf de volgorde van de migraties vast.

## 5. Buiten de milestone

| Onderdeel | Reden | Milestone |
|-----------|-------|-----------|
| Andere datum met drie voorstellen, dit jaar niet, toch plannen, meeschuiven bij `relatief` | Volgen op de kalender; houdt M2 klein | 3 |
| Dashboard en `waarschuwing.js` | Zonder script werkt alles (ADR-002) | 3 |
| Container `api`, robottokens, `/tokens`, entrypoint `intern`, netwerk `koppeling` (ADR-005, ADR-013) | Pas nodig met de eerste integratiecontainer | 3 |
| Vakantie-import en evenementen van Uit Dordrecht (ADR-017) | Vraagt `api` en tokens; met de hand invoeren dekt M2 | 3 |
| Lezen van dajaks.nl en concepten naar WordPress (ADR-012) | Testvolgorde van ADR-012 en akkoord per stap | 3 of later |
| Standaardkeuzes voor WordPress en het veld organisator, met de opschoonstap (ADR-006) | De keuzelijsten komen pas met het lezen van de site; zo komt er in M2 geen persoonsgegeven bij | met ADR-012 |
| Eenmalige import van de planning (ADR-016) | Draait na de eerste geslaagde lezing van de site | met ADR-012 |
| Mail, ongedaan maken, CSV | Besluiten van de stakeholder: niet in v1 | geen |

## 6. Besluiten van de stakeholder

Alle vragen zijn op 2026-12-24 beantwoord volgens de aanbeveling van apex.

| # | Vraag | Besluit |
|---|-------|---------|
| 1 | ADR-016 en ADR-017 vaststellen vóór de bouw van M2-05 tot en met M2-09 | Vastgesteld |
| 2 | Robottokens in #31 | Nu inloggen, sessies en rechten; tokens krijgen een aparte beoordeling door een mens vóór de API live gaat (milestone 3) |
| 3 | #28 | Een aparte superuser alleen voor `db-init.sh`; `planner` wordt een gewone eigenaar |
| 4 | Images en imagescan | Een build-workflow in CI zoals in botenloodsbeheer, met imagescan vóór de uitrol (M2-11) |
| 5 | `waarschuwing.js` en het dashboard | Naar milestone 3 |
| 6 | Moment van de uitrol | Aan het eind van M2, na #31 |
| 7 | #22 | Optie (c), opgenomen in ADR-015 v1.3.0 |
| 8 | #19 | Mee in M2 |

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v0.1.0 | 2026-12-24 | Eerste voorstel |
| v0.2.0 | 2026-12-24 | Besluiten van de stakeholder verwerkt (§6); afgestemd |
| v0.3.0 | 2026-12-24 | M2-07: duur in dagen, `relatief` vanaf de berekende datum, verwijderen, herrekenen vanaf vandaag (besluiten stakeholder, ADR-016 v1.6.0) |
| v0.4.0 | 2026-12-24 | M2-08: kalender als lijst per week, elke wijziging met de hand beschermt, klaar alleen te lezen, eigen activiteit verwijderen, `actor_rol` (besluiten stakeholder) |
| v0.5.0 | 2026-12-24 | M2-09: W4 en W6 (besluiten stakeholder, ADR-016 v1.9.0) |
| v0.5.1 | 2026-12-28 | Criterium 5 van M2-11: `/herstel` bestaat niet (#60) |
