# Statische securityanalyse milestone 2

**Datum:** 2026-12-24
**Door:** aegis
**Scope:** de hele codebase op `main` (commit 52e3b5d), met nadruk op M2-01 tot en met M2-09 (`git log 7f7932d..main`). Getoetst tegen ADR-001, 006, 007, 009, 010, 011, 013, 015 en 016 en `docs/PROJECT-OVERLAY.md` §5, §6 en §8. Robottokens, `api` en WordPress vallen erbuiten (milestone 3).
**Soort:** statische analyse met reproducties in de eigen testdatabase `planner_aegis_m2_test`. Geen pentest en geen live test.

## Oordeel

Goed genoeg voor milestone 2. Binnen de beoordeelde scope heb ik geen bevinding met ernst hoog of middel gevonden. Standaard geweigerd, CSRF, de databaserechten en de grenzen op id's houden over alle nieuwe routes stand. Er zijn twee nieuwe bevindingen met ernst laag en een aanvulling op een bestaand issue.

| ID | Ernst | Bevinding | Issue |
|----|-------|-----------|-------|
| AEG-M2-01 | laag | `GET /gebruikers/hervat` geeft een 500 bij een id boven 2^31 − 1 | #58 |
| AEG-M2-02 | laag | Meldknop voor lekken staat uit, geen `SECURITY.md`, geen alerts | #59 |
| aanvulling | laag | Race: opslaan van X terwijl Y (relatief naar X) verdwijnt geeft een 500 | #47 (reactie) |

## Bevindingen

### AEG-M2-01 Hervatten met een groot id (laag)

**Waar.** `app/gebruikers.py`, functie `hervat`, de regel met `db.session.get(Gebruiker, wacht["id"])`.

**Wat.** Is de inlog ouder dan 10 minuten, dan onthoudt een beheerroute zoals `POST /gebruikers/<id>/rol` het id uit het adres in de sessie. `hervat` leest dat account zonder de grens `MAX_ID` die `planning`, `vaste_activiteiten` en `vaste_gegevens` wel hebben. PostgreSQL weigert het getal voor `integer`. Alleen een beheerder bereikt de route, en er lekt niets: debug staat uit en de parameters zijn verborgen.

**Reproductie.** `test_routes_m2.py::test_grote_id_in_onthouden_handeling`. Bij id 2^31 − 1 (positieve controle) geeft `GET /gebruikers/hervat` 200 met "een account dat niet meer bestaat". Bij 2^31 en 2^64 volgt 500 met `NumericValueOutOfRange`. De POST op `hervat` geeft 422, omdat `_vergrendel` het id in een dict opzoekt.

**Voorstel.** Dezelfde grens als in de andere blueprints: buiten `0 < id <= MAX_ID` geldt het account als onbekend.

### AEG-M2-02 Melden van een lek en kwetsbaarheden zien (laag)

**Waar.** `.github/ISSUE_TEMPLATE/config.yml` en de instellingen van de repository.

**Wat.** De sjabloonkeuze verwijst naar `security/advisories/new`, maar de API geeft voor private vulnerability reporting `enabled: false`. Er is geen `SECURITY.md`. Botenloodsbeheer heeft beide. De Dependabot-alerts staan in beide repositories uit (`vulnerability-alerts` geeft 404). `uv audit` draait alleen bij een pull request, en Dependabot stelt pas na 14 dagen cooldown een versie voor.

**Voorstel.** Meldknop aan (stakeholder, instelling naar buiten), `SECURITY.md` overnemen van botenloodsbeheer, en alerts aan of een wekelijkse `uv audit`.

### Aanvulling op #47: race tussen opslaan en verwijderen

**Waar.** `app/domein/ideeen.py`, `herreken`; route `POST /vaste-activiteiten/<id>`.

**Wat.** `wijzigen` vergrendelt alleen X. `herreken` laadt ook Y, die via `relatief` van X afhangt. Verwijdert een tweede bewerker Y tussen laden en flush, dan geeft het bijwerken van Y's ideeën `StaleDataError`. Er gaat geen gegeven verloren; de transactie draait terug.

**Reproductie.** `test_race_m2.py`: de verwijdering draait in een eigen app-context tussen laden en flush. De race geeft precies 500 en Y is echt weg. De positieve controle zonder tweede bewerker geeft 302.

**Voorstel.** In de reactie op #47: de afhankelijke vaste activiteiten vergrendelen op volgorde van id, of de fout opvangen met 409.

## Wat ik heb gecontroleerd zonder bevinding

### Databaserechten na M2-02

Uitgevoerd met `test_rechten_m2.py` op `upgrade head` (migratie 0010), met `has_table_privilege` en `has_column_privilege` per rol, tabel, kolom en recht.

| Rol | Tabel | Rechten |
|-----|-------|---------|
| planner_web | activiteit, vaste_activiteit, vaste_activiteit_datum, wekelijkse_tocht | SELECT, INSERT, UPDATE, DELETE |
| planner_web | vakantie | SELECT, DELETE; INSERT en UPDATE op naam, van, tot, herkomst |
| planner_web | evenement | SELECT, DELETE; INSERT en UPDATE op naam, van, tot, zeker, herkomst |
| planner_web | feestdag | SELECT; UPDATE op naam, datum, herkomst |
| planner_web | logregel | SELECT, INSERT |
| planner_web | overige uit M1 | ongewijzigd ten opzichte van het rapport van M1 |
| planner_taken | activiteit, feestdag | SELECT, INSERT |
| planner_taken | vakantie, evenement, wekelijkse_tocht, vaste_activiteit, vaste_activiteit_datum | SELECT |
| planner_taken | logregel, taakrun, gebruikte_challenge | ongewijzigd ten opzichte van M1 |

Beide rollen zijn geen superuser, mogen geen rollen of databases maken, hebben geen BYPASSRLS, geen CREATE op `public`, geen reeksen, geen lidmaatschap van een andere rol en geen standaardrechten. `planner_taken` heeft niets op `gebruiker`, `passkey` en `uitnodiging`. De rol `planner` is clusterbreed geen superuser en mag geen rollen of databases maken. In de dev-database (alleen gelezen, op migratie 0008) zijn alle tabellen en de database van `planner`.

24 verboden handelingen geven `permission denied`, zoals `planner_web` die `bron_sleutel` zet, een feestdag toevoegt of `jaar` wijzigt, en `planner_taken` die een activiteit bijwerkt of verwijdert. 9 toegestane handelingen slagen als positieve controle.

### Routes, rollen en invoer

Uitgevoerd met `test_routes_m2.py` (8 tests, 7 geslaagd; de mislukte is AEG-M2-01):

- **CSRF.** Alle 37 POST-routes geven als beheerder zonder token 400 met de melding van `formulier_verlopen`. Er komt geen logregel bij, de status van de proefactiviteit blijft gelijk en de sessie blijft geldig. Positieve controle: met token zet dezelfde beheerder de status op klaar.
- **Grote id's.** Elke route met `<int:...>` buiten `/gebruikers` geeft voor 0, 2^31, 2^63 − 1, 2^63, 2^64 en 10^30 precies 404, voor GET en POST (114 combinaties). `/gebruikers/<id>/rol` geeft daarbij 422. Positieve controle: het bestaande id geeft 200.
- **Paginanummer.** `?pagina=` met 30 negens, 2^63, −1, `1e9` en Arabische cijfers geeft 200 op `/planningslog` en `/log`.
- **Kijker.** Opslaan, status, verwijderen en toevoegen geven met geldig token 403. Naam, status en aantal activiteiten blijven gelijk. De kijker leest de activiteit zonder formulieren en zonder log. Positieve controle: de bewerker zet dezelfde status.
- **Wekelijkse tochten.** De bewerker krijgt 403 op lijst, toevoegen, wijzigen en verwijderen, en de tocht blijft gelijk. Positieve controle: de beheerder wijzigt de naam.
- **TOTP-melding op `/status` (M2-04).** Met een geheim onder een andere sleutel en een hartslag tonen `/status` en `/status.json` "1 account heeft een TOTP-geheim …". De naam van het account, beide sleutels en het geheim staan er niet in.
- **Opnieuw uitnodigen (M2-03).** Een andere rol geeft 422; de rol blijft kijker en er komt geen logregel bij. Dezelfde rol geeft een nieuwe link.

Verder op basis van de code:

- **Standaard geweigerd.** Elke nieuwe endpoint uit M2-06 tot en met M2-08 staat bewust in een lijst in `app/rollen.py`. De url_map-test in `tests/test_rollen.py` sluit per rol de eigen lijst uit en noemt de nieuwe paden. `planning` scheidt lezen en wijzigen in eigen endpoints, zodat de kijker alleen GET heeft.
- **IDOR.** Er is geen commissie per account (ADR-015), dus een object van een andere commissie is geen grens. Objecten hangen niet aan een account.
- **Invoer.** Tekst is begrensd en printbaar, keuzes komen uit vaste lijsten, getallen uit `[0-9]{1,6}` met grenzen, datums tussen 2000 en 2100. Een kring via `relatief` wordt bij opslaan geweigerd en `datums()` houdt hem ook bij het rekenen tegen.
- **Uitvoer.** Geen `|safe`, `Markup`, `render_template_string` of inline script. Ingevoerde waarden komen geëscaped terug.
- **Foutpagina's en logs.** Geen debug, geen eigen 500-pagina met details. Nieuwe logregels noemen alleen de foutklasse. `uv audit --frozen` op 2026-12-24: geen bekende kwetsbaarheden in 42 pakketten.
- **Geheimen.** De diff `7f7932d..main` bevat geen e-mailadressen, IP-adressen buiten 127.0.0.1, sleutels of serverpaden.
- **CI en images.** `test.yml` heeft alleen leesrechten en draait `uv audit`. `dependabot.yml` dekt uv, actions, docker en docker-compose. `main` is beschermd met de check `test` en zonder force-push. Het Dockerfile wijkt van botenloodsbeheer af in de dev-stage en de logklasse; die volgt in M2-11.

## Restpunten zonder issue

- **ADR-001.** Uitloggen beëindigt de sessie niet op de server; een kopie van de cookie werkt tot 12 uur na de inlog.
- **ADR-015.** Een bewerker wijzigt alle commissies en vaste gegevens; de beheerder ziet het in het filter van het planningslog. Een verzoek tijdens een rolwijziging eindigt met de oude rol.
- **M2-11 (#11).** Rem op `/inloggen` en `/uitnodiging`, grens op de grootte van een verzoek (de applicatie zet geen `MAX_CONTENT_LENGTH`), toegangslog met gemaskeerde code, koppen, imagescan en build-workflow.
- **ADR-007 en #48.** De ADR noemt "bijwerken" van `activiteit` door `planner_taken`; de migratie geeft het niet. Strenger is goed; de ADR-tekst kan mee met #48 (reactie geplaatst).
- **Milestone 3.** `planner_web` mag elke kolom van `activiteit` wijzigen, ook `status` naar `concept` of `op_de_site`. Nu bewaakt de code dat. Kijk bij de koppeling met WordPress of kolomrechten of een trigger de status van WordPress beschermen.

## Niet getoetst

- Geen live test tegen de dev-stack, geen browsertest en geen e2e-run apart; de volledige suite (1469 tests, met e2e) slaagde wel.
- Andere races dan die rond `herreken` heb ik op de code beoordeeld en niet nagespeeld.
- Images niet gescand (M2-11). `uv audit` ziet alleen wat in OSV staat.
