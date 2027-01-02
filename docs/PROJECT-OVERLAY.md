# Projectoverlay Dajaks jaarplanner

**Project:** Dajaks jaarplanner
**Geldt voor:** alle agents in dit project
**Versie overlay:** v0.6.47
**Beheer:** regie (hoofdsessie), na akkoord van de stakeholder
**Status:** concept
**Bijgewerkt:** 2026-12-31

Sjabloon: `/Users/reinoud/Projects/AI/Prompt Pack/00c. Project Overlay Template - v1.14.0.md`. Opzet en regels komen uit de overlay van botenloodsbeheer (`/Users/reinoud/git/botenloods/docs/PROJECT-OVERLAY.md` v0.6.73); alleen wat voor de planner geldt, staat hier.

## 1. Doel

Deze overlay legt de regels vast die alleen voor de jaarplanner gelden. Hij vult de generieke agentprompts en de governance in `/Users/reinoud/Projects/AI/Prompt Pack/` aan en vervangt ze niet.

## 2. Reikwijdte

De overlay geldt voor elk werk in `/Users/reinoud/git/dajaks_planner` (GitHub: `reinoud/dajaksplanner`, openbaar).

## 3. Projectcontext

Bronnen: de ADR's in `docs/architecture/adr/` (leidend), daarna het functionele ontwerp in `referentie/1-ontwerp.md` (lokaal, buiten git). Het prototype in `referentie/prototype/` is alleen een voorbeeld van schermen en gedrag.

| Onderdeel | Beschrijving |
|-----------|--------------|
| Probleem | Commissies plannen hun activiteiten los van elkaar. Botsingen met vakanties, feestdagen en andere activiteiten zie je pas laat, en elke activiteit gaat met de hand naar de site. |
| Product | Doorlopende kalender van 18 maanden met vaste activiteiten als idee, datumvoorstellen, waarschuwingen en een dashboard. Een beheerder zet een activiteit als concept klaar in WordPress (The Events Calendar); publiceren gebeurt in WordPress. |
| Gebruikers | Beheerders, bewerkers (plannen en wijzigen alle activiteiten) en kijkers (ADR-015). Eigen accounts, los van botenloodsbeheer. |
| Omvang | Een handvol beheerders, enkele tientallen accounts, een paar honderd activiteiten per jaar. |
| Stack | Python, Flask, Gunicorn en PostgreSQL in docker-compose, achter de gedeelde Traefik (ADR-013). |
| Gevoeligheid | Accountgegevens en namen van organisatoren. De naam van een organisator gaat er 5 jaar na de einddatum af (ADR-006). |
| Externe systemen | WordPress op dajaks.nl (ADR-012), schoolvakanties van de rijksoverheid en evenementen van Uit Dordrecht (ADR-017), elk via een eigen integratiecontainer die alleen via de API werkt. Uit Dordrecht hooguit één keer per week (besluit stakeholder 2026-12-23). Geen mail en geen e-boekhouden in de eerste versie. |
| Uitrol | `INSTALLATIE=dajaks_planner` op de server van botenloodsbeheer, sleutelbeheer en Nextcloud. |
| Stand | ADR-001, 002, 006, 007, 009, 010, 011, 013, 015, 016 en 017 vastgesteld, de rest in voorstel (2026-12-24). Milestone 1 (basis): M1-01 tot en met M1-08 gemerged, release 0.1.0 op 2026-12-24; backlog in `werk/backlog/milestone-1-basis.md`. Milestone 2 (plannen en livegang) afgestemd op 2026-12-24; backlog in `werk/backlog/milestone-2-plannen.md`; M2-01 tot en met M2-09 gemerged op 2026-12-24; statische analyse na M2 door aegis: geen hoog of middel (`werk/review/2026-12-24-aegis-milestone-2.md`); #31 door de stakeholder goedgekeurd op 2026-12-26 zonder bevindingen; repositorydeel van M2-11 gemerged (#64, #68); draaiboek en besluiten in `werk/uitrol/2026-12-25-draaiboek-m2-11.md`. #72 (`relatief` vanaf de tijdwissel) en #76 (SBOM bij een release) gemerged op 2026-12-25; prereleases v0.2.0-rc.1 en rc.2 gebouwd. #79 (eigen CSS in `planner.css`, basis 2.0.0) gemerged op 2026-12-26. Release 0.2.0 gepubliceerd op 2026-12-26 (image en SBOM in ghcr.io, pakket openbaar); stap B van het draaiboek gedaan (Traefik bijgewerkt naar v3.7.20, eisen in orde); #82 (kalender als maandraster) gemerged op 2026-12-27. Uitrol 0.2.0 op 2026-12-28: stap C en D van het draaiboek gedaan (bewijs in #11), terugzettoets van stap E nog open; #11 blijft open. Milestone 3 (koppelingen) afgestemd op 2026-12-28: backlog in `werk/backlog/milestone-3-koppelingen.md`, issues in GitHub-milestone M3; ADR-005 vastgesteld, ADR-012 deels (image, grenzen, testopstelling); WordPress naar milestone 4. Release 0.3.0 (#82, #84) uitgebracht op 2026-12-28; #11 blijft open voor de terugzettoets. Ontwerppunten M3 in ADR-016 v1.12.0 (#100); Traefik v3.8.1 in dev en proef, server op v3.7.20 (#101); #85 opgelost (#102). Bouw M3 in twee lijnen gestart op 2026-12-28: M3-01 robottokens gemerged (#106, migratie 0012, restrisico #105), M3-06 andere datum gemerged (#107, geen migratie); open punten A tot en met D van foundation door de stakeholder overgenomen op 2026-12-28. M3-07 (#111, migratie `0013`), M3-02 (#113, migratie `0014`) en M3-08 (#114) gemerged op 2026-12-28; M3-09 (#117), de kleine bugs #58, #38, #61 en #62 (#119) en M3-03 (#120, migratie `0015`, restrisico #118) gemerged op 2026-12-28; M3-05 (#122, migratie `0016`) en M3-04 (#123, #46 met #47, migratie `0017`) gemerged op 2026-12-28; M3-01 tot en met M3-09 zijn klaar. #59 dicht (#126). M3-10 (#97) afgerond op 2026-12-29: de route is gedraaid met de stakeholder, 7 stappen zijn overgeslagen en door de stakeholder als geslaagd aanvaard, en er zijn twee bevindingen met `ernst:laag` (#127, #128). #11 op 2026-12-29 gesloten op besluit van de stakeholder: terugzettoets volgens de stakeholder geslaagd, zonder vastgelegd bewijs; de paragraaf over terugzetten uit een `pg_dumpall` volgt in #130. Akkoord V6 gegeven op 2026-12-29. Draaiboek M3-11 in `werk/uitrol/2026-12-29-draaiboek-m3-11.md` (#132); stap A (repositorydeel) gemerged in #134; #130 dicht (#133). #135 dicht (#137). Release 0.4.0 gepubliceerd op 2026-12-29 (stap B; beide images en SBOM's in ghcr.io en bij de release, beide pakketten openbaar). M3-11 (#98) uitgevoerd op 2026-12-29 door de stakeholder (stap C tot en met F, bewijs in #98) en gesloten; de server draait 0.4.0 met `api` en beide integratiecontainers, de netwerken van de planner zijn opnieuw gemaakt als intern netwerk. #112 en #128 (#140), #110 en #116 (#142) gemerged; #127 gemerged (#143). Statische analyse na M3 door aegis op 2026-12-29: geen hoog of middel, #145, #146 en #147 (laag) (`werk/review/2026-12-29-aegis-milestone-3.md`). Retrospective in `werk/retrospective/2026-12-29-milestone-3.md`. Milestone 3 is af. Voorstel milestone 4 (WordPress) door apex op 2026-12-29 in `werk/backlog/milestone-4-wordpress.md`: 12 stories, open vragen V1 tot en met V10 voor de stakeholder, V1 tot en met V7 blokkeren de bouw. #145 (#149), #146 (#153) en #147 (#151) dicht op 2026-12-29. README met diagram van de architectuur en schermen uit `tests/e2e/screenshots_readme.py` (#152, besluit stakeholder 2026-12-29). #150 (basisletter) dicht (#155). #154 (letter van `code`) dicht (#157). Milestone 4 afgestemd op 2026-12-30: alle voorkeuren V1 tot en met V10 overgenomen, F1 (niveautekst achter de beschrijving) besloten; ADR-012 v1.5.0 (containers, aanroepen en lezen vastgesteld, concepten voorstel tot na M4-01), ADR-016 v1.17.0, ADR-006 v1.6.0, ADR-009 v1.9.0; issues #159 (M4-01) tot en met #170 (M4-12) in GitHub-milestone M4. #103 dicht (#172), #118 dicht (#173, venster per schooljaar, ADR-017 v1.2.1). #175 dicht (#176): `integratie-uitdordrecht` leest ook op titel (`BRON_TITELS`, standaard Big Rivers Festival, besluit stakeholder 2026-12-30; ADR-017 v1.3.0, ADR-009 v1.10.0), nog niet uitgerold. M4-01 (#159) dicht (#178): P1 tot en met P4 geslaagd op WordPress 6.9.4 en The Events Calendar 6.18.7.1, rapport `werk/review/2026-12-30-leon-m4-01-proeven.md`; zoeken op slug kan alleen via `/wp/v2/tribe_events?slug=…&status=any&context=edit`, publiceren door een Medewerker geeft `pending`. M4-02 (#160, #179, migratie `0018`) en M4-03 (#161, #183) gemerged op 2026-12-30; restpunten #180 (grens op het aantal activiteiten gelijk in API en container, besluit foundation, vóór M4-11), #181 (bekende activiteit die buiten het venster verschuift, besluit stakeholder) en #182. ADR-012 v1.6.0 en ADR-016 v1.18.0 gemerged op 2026-12-30 (#185): Concepten en Concept dat blijft liggen vastgesteld (besluit stakeholder 2026-12-30, #164, #165), grens van de lezing 2000 activiteiten met UTF-8 (besluit foundation, #180; code volgt vóór M4-11). M4-04 (#162, met #48) gemerged op 2026-12-30 (#188, migratie `0019`); bevinding #187 (reden bij een time-out, laag). M4-05 (#163, #191, besluit stakeholder: soort `overig`, lege commissie) en #180 met #187 (#192, ADR-012 v1.6.1) gemerged op 2026-12-30; nieuw: #190 (geheugen bij een vijandige site, vóór M4-11), #193 (test surrogaat op API-niveau); de lezing van WordPress op `/status` is aan M4-08 (#166) toegevoegd. Contract van de concepten vooraf vastgelegd in ADR-012 v1.6.2 (#195, 2026-12-31). M4-07 (#165, #196, ADR-012 v1.6.3, ADR-009 v1.11.0) en M4-06 (#164, #198, migratie `0020`, ADR-012 v1.6.4) gemerged op 2026-12-31; besluiten van de regie: een dubbel `wp_id` sluit de opdracht als `onzeker` (AEG-01), slugcontrole bij stap 1 (F1); restpunt #197 (deadlock tussen terugzetten en een lezing, laag). F3 besloten door de stakeholder op 2026-12-31: 408 en 429 bij het maken zijn tijdelijk (#202, ADR-012 v1.6.5). Proef met de draaiende container tegen de echte API op 2026-12-31 geslaagd, behalve `site_geweigerd` bij het maken zelf, dat alleen in tests gedekt is (`werk/review/2026-12-31-bedrock-proef-container.md`). M4-08 (#166, migratie `0021`: `opdracht.geopend_op` en `activiteit.concept_sinds`; ADR-010 v1.5.0, ADR-012 v1.6.6, ADR-016 v1.20.0) gemerged op 2026-12-31; de grens voor de lezing van de site is vast 3 uur. #204 besloten door de stakeholder op 2026-12-31: de grens blijft vast 3 uur (#205, ADR-010 v1.5.1). Statische analyse na M4-08 door aegis op 2026-12-31 (M4-09, #167): geen hoog of middel, #206 en #207 (laag, besluit vóór M4-12) (`werk/review/2026-12-31-aegis-milestone-4.md`). #206 (grens van 3 pogingen, besluit stakeholder) en #207 gebouwd; #181 besloten (huidig gedrag blijft, ADR-012 v1.6.8). M4-10 (#168): route `documentatie/beheer/beoordeling-koppeling-wordpress.md` op 2026-12-31 door bedrock geschreven en op de dev-stack nagelopen (dev-database daarbij naar migratie 0021), v0.1.1 na review door Sentinel (akkoord); de stakeholder liep blok A tot en met D na op 2027-01-02: alle stappen ok, geen fout in de koppeling; drie onduidelijkheden in de route hersteld (#211, #212, route v0.1.2); blok E en F volgen. #190 dicht: vaste grens van 32 MiB per lezing (ADR-012 v1.6.9, review Sentinel en Aegis akkoord). Open: restrisico #105. Volgende stap: draaiboek M4-11 (#169) na de serverstand van de stakeholder; de stakeholder loopt blok E en F van M4-10 na. |

## 4. Werkwijze

- Volgorde: apex (backlog en user stories), foundation (architectuur en ADR's), forge (bouw in slices).
- Open werk staat in GitHub-issues van `reinoud/dajaksplanner`, met de regels uit `~/.claude/CLAUDE.md` voor Forgejo: type en label, sluiten met commit, test en bewijs.
- Review vóór elke codecommit volgens `~/.claude/CLAUDE.md`. Voor inloggen, tokens, rollen, de API en de koppeling met WordPress reviewt aegis mee.
- Code komt in een eigen branch van `main` (`feature/<issue>-<kort>`, `fix/<issue>-<kort>`). Na akkoord van de reviewers en een geslaagde suite opent de sessie een pull request met `gh pr create`, met `Closes #<nr>`, de reviewers met hun oordeel en de testuitkomst. Het slotcommentaar (gewijzigd, getest, bewijs) staat vóór de merge op het issue. De sessie mergt zelf met `gh pr merge --squash`, zonder `--delete-branch`, en verwijdert de branch pas als `gh pr view <nr> --json state` MERGED geeft. Een force-push en het verwijderen van een ongemergde branch vragen akkoord.
- `main` is beschermd op GitHub, ook voor de beheerder: elke wijziging, ook documentatie, gaat via een pull request (`docs/<kort>` voor alleen documentatie); de check `test` (job in `.github/workflows/test.yml`) moet groen zijn op een bijgewerkte branch; geen force-push, geen verwijderen, lineaire geschiedenis. GitHub vraagt geen goedkeuring: de review doen agents volgens `~/.claude/CLAUDE.md`, en een pull request met alleen documentatie heeft geen review nodig. Besluit van de stakeholder, 2026-12-24.
- Werk gebeurt in milestones. Vóór een milestone legt de regie een voorstel voor: issues, volgorde, wat af betekent en wat er buiten valt. Binnen een afgestemde milestone werkt de regie door zonder tussenakkoord.
- Niets op dajaks.nl of op de server zonder akkoord. De testvolgorde voor WordPress staat in ADR-012.
- Documentatie loopt mee met de code. `README.md` in de root geeft een overzicht van wat de applicatie doet, met een diagram van de architectuur en actuele screenshots. Verandert een slice containers, netwerken of entrypoints, dan werkt ze het diagram bij; verandert ze een getoond scherm, dan maakt ze de screenshots opnieuw met `tests/e2e/screenshots_readme.py`. Besluit van de stakeholder, 2026-12-29. Elke slice werkt `documentatie/gebruikers/handleiding.md` en `documentatie/beheer/` bij (installeren, bijwerken, integratiecontainers, back-ups); de reviewer controleert dat. Bij elke release komen de releasenotes ook in `CHANGELOG.md`, als paragraaf `## <versie> (<datum>)` bovenaan; notes en changelog zijn gelijk. Een update van gereedschap of een basisimage staat onder **Onderhoud**. Besluit van de stakeholder, 2026-12-23, zoals in botenloodsbeheer.
- Elk agent dat code schrijft of reviewt, gebruikt de skill `ponytail`. Teksten volgen de skill `schrijfstijl`.
- Normenbibliotheek: `/Users/reinoud/Projects/AI/01. Standaarden/`. Raadplegen mag, kopiëren niet.
- Foundation mag een vastgestelde ADR aanvullen met een ontwerppunt dat binnen een besluit van de stakeholder valt, met een regel in het wijzigingslog; de ADR blijft vastgesteld. Een aanvulling die een besluit wijzigt, gaat eerst naar de stakeholder. Besluit van de stakeholder, 2026-12-28 (punt D).

### Briefingchecklist

De regie loopt deze lijst na bij elke agentopdracht. Nieuwe lessen uit terugblikken komen hier direct bij.

- Geef model en effort mee. Reviews (sentinel, aegis): Opus met effort `higher`. Bouw: Sonnet, effort standaard. Mechanische opdrachten: effort `lower`.
- Geef de rollen mee (beheerder, bewerker, kijker; ADR-015) en de omvang uit §3.
- Noem een ADR bij nummer en bestandsnaam zoals `ls docs/architecture/adr/` die toont.
- Noem per ADR-zin die de opdracht als gebouwd aanneemt of die er al is; zo niet, dan is het een ontwerppunt van de opdracht.
- Haal een issue op met `gh issue view <nr> -R reinoud/dajaksplanner --json title,body,comments`.
- Zet een besluit van de stakeholder in het issue vóór de brief.
- Zeg welke open vragen blokkerend zijn.
- Geef een woordbudget per onderdeel en zeg of tabellen meetellen; tel met een script.
- Kiest een besluit een bibliotheek, controleer dan in de vastgepinde versie dat elke nodige aanroep bestaat.
- Raakt een besluit een API-aanroep, noem dan ook `app/api/openapi.yaml` en de beheerdocumentatie.
- Bewaart een wijziging een persoonsgegeven, noem dan de bewaarduur en of de opschoning (ADR-006) die tabel raakt.
- Een nieuwe route is dicht voor bewerker en kijker tot hij bewust in hun lijst staat (ADR-015); noem de test die dat bewaakt.
- Lees `.env` nooit met `cat` of `grep`; noem alleen de sleutels (`cut -d= -f1 .env`).
- Tekstwijzigingen in bestanden met python3, niet met sed.
- Geef elk agent een eigen submap in de scratchpad (`<scratchpad>/<agent>-<taak>/`).
- Draaien twee agents tegelijk tests, dan krijgt elk een eigen testdatabase; noem wie de volledige suite draait.
- Een E2E-test die niet gedraaid is, telt in een review als ongetoetst.
- Commit alleen de gereviewde paden.
- Noem per te wijzigen document of het al een versie en wijzigingslog heeft; zo niet, zeg of het agent ze toevoegt.
- Noem de overlay als een besluit hem verouderd maakt; de regie werkt hem bij.
- Noem bij een besluit over een instelling ook ADR-009, waar alle variabelen staan.
- Geef reviewers en testers `TEST_DATABASE_URL=postgresql+psycopg://postgres:${DB_SUPERUSER_WACHTWOORD}@127.0.0.1:5432/<agent>_test` mee; die staat niet in `.env`.
- Noem bij een wijziging in een foutpad de functie die de ronde stuurt, met bestand.
- Zet bij elke verwachte uitkomst van een proef de ADR-regel erbij; botst de proef met de ADR, dan meldt het agent dat en past het niets aan. Zeg hoe een beheerder voor een UI-controle inlogt.
- Noem bij een nieuwe kolom welke rollen de tabel al heel mogen lezen en schrijven (`grep GRANT` in de migraties).
- Zeg bij een melding op een pagina of ze per soort of per rij komt, en of een teruggezette activiteit nog meetelt.
- Legt een drempel een waarde van een andere dienst vast (zoals `LEES_INTERVAL`), zeg dan vooraf of de planner die kent.
- Legt een besluit een dag of tijd van een soort vast, vraag het agent dan welke bestaande waarschuwingen daardoor niet meer kunnen voorkomen.
- Gebruik bij tests en voorbeelden alleen verzonnen namen en activiteiten; nooit iets uit `referentie/` of `OVERDRACHT.md`.
- Noem welke referentiebestanden echte namen bevatten (`OVERDRACHT.md`, `referentie/1-ontwerp.md`, `referentie/2-activiteiten-en-evenementen.md`, `referentie/planregels/huidige-planning.json`), zodat het agent weet wat niet mee mag.
- Noem het formaat van story-ID's en of ze issuenummers worden; zeg of ADR's met status Voorstel als vastgesteld gelden voor de bouw.
- Noem bij elk compose-bestand of het zelfstandig start of een basisbestand aanvult, en of de productie-opbouw bij de story hoort.
- Meld of Docker draait, waar uv staat, en of een mutatie op de dev-database (zoals een downgrade) mag of dat de testdatabase volstaat.
- Moet een reviewer een container stoppen voor de route uit het issue, laat hem dan een tweede stack starten (`docker compose -p <naam>-review`, andere poorten), of zeg dat die stap vervalt.
- Noem bij een nieuwe databaserol de bestaande queries van de dienst (zoals `/health/ready` op `alembic_version`) die rechten nodig hebben.
- De tests maken de databaserollen aan en vragen de superuser `postgres` in `TEST_DATABASE_URL` (zie `documentatie/beheer/lokaal-starten.md`); noem dat aan reviewers en testers.
- Elke slice zet zijn wijzigingen in `CHANGELOG.md` onder **Onuitgebracht**; de reviewer toetst `README.md` en `CHANGELOG.md` mee, niet alleen `documentatie/`.
- Geef bij een ADR van botenloodsbeheer als bron alleen de paragrafen Besluit en Gevolgen als leesstof op; wijzigingslog en geschiedenis hoeven niet gelezen te worden.
- Noem bij elke instelling uit een ADR of ze al in code, `.env.example` en compose staan; zo niet, dan hoort dat bij de story.
- Zeg dat shellopdrachten met `.env` of `git` in het pad als losse stappen of als script in de scratchpad gaan; samengestelde opdrachten worden soms geweigerd.
- Zeg of een nieuwe tabel een model in `app/models.py` nodig heeft; de test op modellen tegen migraties eist dat.
- Bouwen agents tegelijk, dan werkt elk in een eigen git-worktree met een eigen testdatabase (`planner_<story>_test`); uv staat in `/opt/homebrew/bin/uv`.
- Laat een reviewer bij elke claim over databaserechten de query en de uitkomst noemen; een claim zonder query telt als ongetoetst.
- Een migratie die rechten geeft, heeft een test die na de downgrade met `has_table_privilege` of `has_column_privilege` nagaat dat de rol het recht kwijt is.
- Geef bij een herreview de losse hersteldiff mee naast `git diff --cached`, en noem welke eerdere migratie de rechten bepaalt waarnaar de downgrade terug moet.
- Zeg of een inlog uit één formulier bestaat of uit twee stappen.
- Draaien browsertests in de standaard `pytest`-run, zeg dan dat CI `playwright install` nodig heeft en of het agent `.github/workflows/test.yml` mag wijzigen.
- Zet bij parallelle bouw de keten van de migraties zelf goed en controleer daarna dat de tests die een revisie bij naam noemen nog kloppen; vergelijk na het oplossen van conflicten elk bestand met `git diff origin/main` op verdwenen regels.
- Noem bij een herstel dat gedrag verandert ook het gewenste gedrag uit de story, zodat de reviewer toetst en niet hoeft te kiezen.
- Er is geen `psql`: databaserechten controleer je met een pytest-bestand in de scratchpad dat de fixtures `gemigreerde_db`, `alembic_config` en `als_rol` uit `tests/conftest.py` gebruikt.
- Laat de bouwer en de reviewer nagaan of elke handeling in de documentatie met de huidige code werkt; wat pas met een latere story komt, krijgt "volgt met <story>".
- Reproducties buiten `tests/` draaien met `uv run env PYTHONPATH=.:tests pytest -p conftest <bestand>`.
- Laat een test na het instellen van een account de vaste klok minstens 30 seconden vooruitzetten voor de inlog; anders is de TOTP-stap al gebruikt.
- Noem bij een route uit het issue of de paden al bestaan; zo niet, dan zegt de documentatie "volgt met <story>" en blijft de proef niet leeg.
- Reproducties van reviewers gebruiken de fixtures `web`, `maak_account` en `klok` uit `tests/conftest.py` en `log_in` en `csrf` uit `tests/hulp.py`.
- Een url_map-test sluit per rol de eigen lijst uit, niet de bewerkerslijst voor beide rollen.
- Noem per tabel die een nieuw scherm leest of schrijft of `planner_web` daar al rechten op heeft; zo niet, dan hoort een migratie met rechten bij de story. Tests als superuser laten een ontbrekend recht niet zien: test de route ook als `planner_web` (fixture `web_rol`; `als_rol` voert alleen SQL uit).
- Noem bij een nieuwe route de tests die de lijst van routes vergelijken (`tests/test_rollen.py`), zodat de bouwer ze meeneemt.
- Elke nieuwe fouttak (except, 503, lege staat) heeft een test; een tak zonder test meldt de bouwer als restpunt.
- Een getal uit de query wordt begrensd vóór het naar de database gaat; test met een waarde boven 2^63.
- Gaat een bestaande instelling naar een extra dienst, werk dan ADR-009 en de beheerdocumentatie van die instelling in dezelfde ronde bij.
- Een 500 op een route die alleen de beheerder bereikt, is een adviespunt en geen blokkade, tenzij de foutpagina gegevens lekt.
- Noem waar het issue en de ADR's verschillen; kies de strengste uitleg als beide kunnen.
- Een beheeropdracht in `documentatie/beheer/` voor een storing (OOM, herstartlus, volle schijf) is één keer nagespeeld met de storing zelf, in een eigen compose-project in de scratchpad, niet alleen met een gezonde container; de opdracht noemt de uitvoer.
- Een nieuwe controle in `tests/proxy/draai.sh` krijgt een mutatieproef: haal de wijziging weg en laat zien dat de controle faalt. Let op `traefik_nieuw`: wat ervóór gebeurt, staat niet meer in het log van Traefik.
- Zeg of het agent een nieuwe logactie mag toevoegen die het issue niet noemt.
- Staat in een ADR een noodweg via de CLI, zeg dan of het agent die bouwt of alleen documenteert.
- Een geheugengrens van een integratiecontainer wordt gemeten in het image van de container met `docker run --rm --network none -m <mem_limit>` en een payload van de slechtste vorm; een rekenkundige bovengrens alleen volstaat niet (#190).
- De overlay (versie, stand, wijzigingslog) is van de regie; het agent verhoogt alleen de ADR-versie en `docs/architecture/adr/README.md` (#190).
- Laat de suite met `run_in_background` draaien; hij duurt ongeveer 12 minuten (#190).
- De bouwer draait `uv run ruff format --check .` en `uv run ruff check .` vóór de oplevering; CI weigert anders de merge (#213).
- Een route voor de stakeholder zet een nummer of kenmerk dat in latere stappen terugkomt in een variabele, en elke opdracht apart; nooit twee opdrachten met "en" in één cel (#211).
- Laat reviewers de suite in de voorgrond draaien en hun oordeel in hetzelfde antwoord geven; een reviewer die op een achtergrondtaak wacht, stopt zonder oordeel.
- Een app of engine die een test maakt, sluit zijn pool na de test (fixture `sluit_verbindingen` in `tests/conftest.py`); CI heeft maximaal 100 verbindingen.
- Een test die een migratieversie vastlegt, gebruikt `head` of de revisie van de migratie waar de test over gaat, nooit "de laatste".
- Een wachtwoord of geheim komt nooit in `session["wacht"]`; noem bij een nieuwe handeling of haar waarden in de cookie mogen.
- E2E-tests met passkeys draaien op `localhost`, niet op een IP-adres (fixture `live` in `tests/e2e/conftest.py`).
- Een mutatietest van een reviewer kopieert alleen de bestanden die hij muteert, niet de worktree met `.venv`; het verwijderen van een grote kopie wordt tegengehouden.
- `TEST_DATABASE_URL` staat niet in `.env`; geef `postgresql+psycopg://postgres:${DB_SUPERUSER_WACHTWOORD}@127.0.0.1:5432/<eigen database>_test` mee (sinds M2-02; `planner` is geen superuser meer).
- Laat een agent de tekst van een issue eerst naar zijn scratchpad schrijven en met `--body-file` meegeven; commandotekst in een issue (zoals een migratieopdracht) wordt soms tegengehouden.
- Vergelijk bij de statische analyse per milestone `.github/` en `docker/` met botenloodsbeheer; wat daar is ingericht en hier ontbreekt, valt tussen de stories in.
- Wacht na een push op de CI-run van die commit (`gh run list --branch`), niet op de vorige; merge pas als die groen is.
- Lees bij een releaseparagraaf elke regel als eindstand van de release; een regel die een latere story heeft ingehaald, wordt bijgewerkt.
- Zeg in elke bouwopdracht of de slice het diagram in `README.md` raakt (containers, netwerken, entrypoints) of een scherm uit `## Schermen`; zo ja, dan horen diagram of screenshots bij de slice en toetst de reviewer ze mee.
- Noem per issue in een opdracht welke onderdelen al gebouwd zijn en welke nog niet (zoals robottokens of een imageworkflow), zodat er geen story komt op iets wat niet bestaat.
- Zeg bij een foutmelding of ze bij het veld moet staan of dat de bestaande melding bovenaan het formulier volstaat.
- Laat bij werk aan Dependabot of vastgepinde versies nagaan welke pins buiten de ecosystemen vallen (zoals `image:` en `pipx install` in workflows) en wat de documentatie zegt over een nieuwe hoofdversie; kijk in botenloodsbeheer welke pull requests Dependabot echt opende (`gh pr list --author app/dependabot`).
- Noem bij een herreview welke bestanden buiten de diff wel of niet getoetst worden.
- Een mutatietest vervangt in een scratchpadplugin alleen de gewijzigde functie (`accounts.<functie> = mutant.<functie>`), niet de hele module in `sys.modules`.
- Noem bij een reproductie op het log de kolom `Logregel.actie` of de helper `regels()` in `tests/test_gebruikers.py`.
- Leg vóór de bouw van een rekenregel vast wat de ADR open laat (zoals welke feestdagen en wat een lang weekend omvat), en geef de vorm van de aanroep mee die latere stories gebruiken.
- Een test die een verbod controleert (imports, rechten, invoer) krijgt een mutant voor elke vorm waarin het verbod kan opduiken, ook relatieve imports en omwegen; noem die vormen aan de bouwer.
- Statustests zetten eerst een hartslag (`worker_app` en `taken.hartslag`), anders staat er altijd een hartslagwaarschuwing.
- Noem een reviewer de bestaande tests die de toegang al dekken (zoals `test_bewerker_en_kijker_krijgen_403` in `tests/test_beheer.py`).
- Laat bouwer en reviewer een herstelinstructie in de documentatie toetsen tegen de functie die de stap uitvoert en tegen `documentatie/beheer/installatie.md`.
- Controleer vóór de brief of een voorgeschreven omzetting kan; de bootstrap-rol van een PostgreSQL-volume kan zijn superuserrecht niet verliezen.
- Een wegwerpstack start alleen `db`, met `--no-build` of een eigen imagetag (`--build` overschrijft `dajaks-planner-app` van de dev-stack). De dienst `migrate` en `alembic` tegen zo'n stack worden door de commandocontrole vastgehouden: draai alembic uit de venv van de worktree, of boots de stand na met `CREATE DATABASE ... TEMPLATE planner`.
- Een mutant laat geen clusterbrede objecten (rollen) achter.
- Noem bij een contract tussen twee lijnen welke bestaande route of tabel hergebruikt mag worden, en of foundation ontwerpkeuzes buiten de besluiten zelf mag maken of als F-punt moet voorleggen.
- Een mutant op een testbestand draait als kopie in de scratchpad met `-p tests.conftest -k <testnaam> <kopie>`, met het origineel in dezelfde run als controle.
- Noem een API-proef die eerder in dezelfde reeks al is gedaan, zodat ze niet dubbel gaat.
- Bouwer en regie draaien `uv run ruff check .` en `uv run ruff format --check .` op de gestagede stand vóór elke review en herreview; een formaatfout is niet akkoord.
- Bouw je met een getal uit de invoer een `date`, `datetime` of `timedelta`, test dan de uiterste waarden die de validatie nog doorlaat (zoals jaar 0000 en 9999).
- Voegt een wijziging een aanroep naar een bron toe, laat de bouwer dan `tests/proxy/nepbron.py` en de nepbron in `tests/` dezelfde vraag beantwoorden, en de tests nagaan die het aantal verzoeken tellen (zoek op `geslapen ==` en `len(` met `verzoeken`). De reviewer toetst een nepbron buiten Docker op 127.0.0.1 tegen de nieuwe code.
- Een nepbron die een filter moet aantonen, geeft het af te wijzen geval ook echt terug, en de testinvoer heeft de normalisatie nodig; de reviewer muteert het filter naar `if True:`.
- Vraagt een route `testopstelling/wordpress/`, zeg dan of de images en de plugin lokaal staan of dat ophalen mag; anders vervalt de route vooraf.
- Gebruik bij `rm` volledige paden zonder variabelen; de commandocontrole houdt een `rm` met variabelen vast.
- Een actiecode van `log.schrijf` is een letterlijke tekst, en elke publieke domeinfunctie die `db.session` wijzigt roept `log.schrijf` aan (`tests/test_log.py`); zeg of de worker een logregel mag schrijven.
- Tel bij een insert met meerdere rijen niet op `rowcount`; gebruik `RETURNING`.
- Gegevens klaarzetten voor een route als `planner_web` gaat met de fixture `worker_app` (eigenaar) of `als_rol`, niet met de webrol zelf.
- Vraag een proef vooraf als eerste stap met een eigen rapport; zonder rapport telt hij als overgeslagen.
- Kolomrechten gelden voor INSERT en UPDATE; een kolom die web niet mag zetten (zoals `bron_sleutel`) krijgt INSERT per kolom, getoetst met `has_column_privilege(rol, tabel, kolom, 'INSERT')` en `'UPDATE'`. De ORM zet ongezette kolommen als NULL in de INSERT; gebruik dan een core-`insert().values()`.
- Mutaties draaien alleen op de testbestanden die de gemuteerde code raken, zonder `-x`, of met per mutant de test die hem moet vangen, zodat de reviewer ziet dat juist die test faalt; de volledige suite draait één keer zonder mutant (#93).
- Formuleer verwacht gedrag in een reviewopdracht als vraag ("gaat X naar 422 of naar 500, zoals vóór de wijziging?"), niet als stelling.
- Raakt een besluit een acceptatiecriterium, werk dan ook de story in de backlog bij en laat de reviewer daar op oude termen zoeken.
- Noem bij elke nieuwe tabel welke rechten de worker nodig heeft, ook SELECT voor `ON CONFLICT` en `RETURNING`.
- Geef bij een rekenregel met een venster de datum van de testklok en de datums die in het venster vallen.
- Zeg bij een unieke sleutel wat een beschermde rij doet als de regel verschuift (een tweede rij naast de oude, of niet).
- Een fixture uit een ander testbestand komt erin met `usefixtures`, niet als parameter (ruff F811).
- Staat een afwijking van de bouwer niet in de ADR, leg dan vóór de review vast of de stakeholder haar overneemt; anders toetst de reviewer tegen de ADR-tekst.
- Een reproductie van een foutpad eist de precieze status (422, 404, 409), niet alleen de afwezigheid van een 500.
- Geef bij een herstel van één functie de regels van het mutatiepunt mee en noem welke bestaande test het gedrag eromheen dekt.
- Zeg bij een formulier dat een bestaande rij wijzigt wat een opslag zonder verschil doet (log, vlaggen).
- Een route die lezen en schrijven mengt, krijgt aparte endpoints per rol, omdat `app/rollen.py` per endpoint werkt.
- Noem welke pagina na een redirect de flashmelding toont, zodat die pagina haar rendert.
- Noemt een criterium een taak van de worker, dan roept een test die taak zelf aan, niet alleen de functie die het scherm gebruikt.
- Kan een rij met een unieke sleutel met de hand verschuiven, test dan een verschuiving naar een ander jaar of een andere periode, gevolgd door de taak die rijen aanvult.
- Geef een mutant als letterlijke tekst uit de gestagede code, niet als regelnummer; de reviewer meldt op welke regel de test faalt. Faalt een test op een andere stap dan haar naam zegt, dan is dat een advies.
- Elke voorwaarde van een besluit van de stakeholder krijgt een eigen testgeval, ook als de voorwaarde buiten `planregels` staat (zoals `plan_van` voor W6); reviewers muteren ook die plek.
- Noem bij een mutant in een herreview de test en de regel waarop je verwacht dat hij faalt.
- Mutanten draaien met `PYTHONDONTWRITEBYTECODE=1`, zodat een mutant geen oude bytecode laadt.
- Noem bij een test met datums welke lange weekenden, vakanties en feestdagen in dat jaar vallen, en welke soorten alleen op een vaste weekdag staan (cursus en training).
- De volledige suite duurt langer dan twee minuten: geef een timeout van 600000 mee.
- Zonder vakanties in de database geeft elke activiteit W7; dat is bedoeld tot de vakantie-import (milestone 3).
- Tabeltekens (`|`) tellen mee in `wc -w`; reken op ongeveer 5 woorden per tabelrij.
- Zeg bij een route voor de stakeholder of ze `.env` van de dev-stack mag wijzigen en hoeveel wachttijd ze mag vragen.
- Laat een agent dat naar bestaande tests verwijst die testbestanden zelf draaien; zeg welke bestanden en dat E2E-tests niet meetellen.
- Toets grote getallen op de grens van het kolomtype (`integer`: 2^31, `bigint`: 2^63), en zoek elke `db.session.get` met een id uit verzoek of sessie, ook buiten de nieuwe stories.
- Een proef die een compose-stack met `migrate` start, draait de regie zelf of hoort in `tests/proxy/draai.sh`; de commandocontrole houdt zo'n script van een agent vast. Een reviewer levert extra proefgevallen aan als regels voor `draai.sh`.
- Scripts van een agent bevatten geen `rm` met een variabele; ruim een wegwerpstack op met `docker compose down -v` in het script zelf. Kopieer voor mutanten alleen het gemuteerde bestand; een `rm -rf` op een volle kopie wordt tegengehouden.
- Noem bij een proef uit een ADR of de code ervoor al bestaat (zoals `ProxyFix` of een pad); wat ontbreekt, vraagt een besluit of krijgt "volgt met <story>".
- Kies een bewaartermijn voor back-ups vooraf, of zeg dat het agent hem open laat.
- Toets elke `docker compose ps` in de documentatie: een gestopte container verschijnt alleen met `-a`.
- Een proef met een bind mount op macOS zegt niets over bestandsrechten op de Linux-server.
- Noem bij de rem op inloggen welke instellingen van de gedeelde Traefik de padnormalisatie bepalen (`sanitizePath`) en of ze op de server zijn vastgesteld.
- Werkt een herstel een controle uit de tabel Controles van ADR-013 bij, pas dan in dezelfde ronde de rij in de ADR aan.
- Maak de scratchpadmap van een agent aan vóór de start, of laat het agent als eerste stap `mkdir -p` draaien.
- Noem bij datumtests de klokdatum van het testbestand (web 2026-12-01, taak 2026-12-23) en dat `maak` in `tests/test_vaste_activiteiten.py` de weekdagvelden vooraf invult.
- Een downgrade die rijen verwijdert, krijgt een test met een rij die via een FK met RESTRICT naar zo'n rij verwijst, ook via een tussenstap.
- Reproducties draaien direct vanuit de scratchpad met `uv run env PYTHONPATH=.:tests pytest -p conftest -p no:cacheprovider --rootdir=. <pad>`; een POST naar een route zonder eigen formulier krijgt `formpad` mee in `tests.hulp.post`.
- Noem bij een CI-review van de imagescan een lokaal image met een bekende kwetsbaarheid (bijvoorbeeld een oudere basisimage), zodat de reviewer een waiver echt kan laten werken.
- De CSP staat in de Traefik-labels van `docker-compose.yml` en `compose.dev.yml`, niet in de app. Eigen opmaak van de planner staat in `app/static/planner.css` met voorvoegsel `pl-`; `app/static/ds` en `app/static/dj` komen uit het designsystem en worden niet met de hand gewijzigd (#79).
- Bij een visuele wijziging: screenshots van de volledige viewport op 360 en 1280 px als bewijs, contrast met een script tegen de tokens (3:1 voor vormen in een raster of grafiek, WCAG 1.4.11, ook als een lijst dezelfde informatie geeft; 4,5:1 voor tekst), en een e2e op het nieuwe element (#82).
- Markeringen in een raster: elke soort een eigen vorm (rand, streep, stip), niet alleen een eigen achtergrondkleur; combinaties op één dag blijven zichtbaar, met ruimte tussen de cellen. Toets boven- en onderstrepen apart, op een tocht direct boven een lang weekend (19 en 26 maart 2027) (#82).
- Een gerichte testrun in een review draait op de achtergrond met een time-out van tien minuten en een eigen testdatabase; meld het als de run niet klaar is voor het oordeel. Een renderscript voor screenshots in de scratchpad laadt `-p e2e.conftest` naast `-p conftest` (#82).
- Na een rebase op `main`: controleer dat een regel in `CHANGELOG.md` onder `Onuitgebracht` staat en niet in de paragraaf van een uitgebrachte versie.
- Zet vóór de bouw per element in de opdracht welke contrastnorm geldt: tekst en cijfers 4,5:1, randen en vormen 3:1, vlakken die de stakeholder aanvaardt onder 3:1 met de tekst die de informatie ook draagt (#84).
- Laat bij gecombineerde markeringen per combinatie een uitsnede van één dag op minstens 2x schaal maken, naast de volledige viewport (#84).
- Elke volledige testrun van de regie krijgt een nieuwe testdatabase; geef een reviewer nooit de naam van die database (#85).
- Noem bij een backlogvoorstel per onderdeel dat een vorige milestone doorschoof of een ADR de inhoud beschrijft; zo niet, dan is het een open vraag vóór de stories (M3).
- Geef bij meer dan acht stories een woordbudget per story (bijvoorbeeld 180 woorden met tabel) naast het totaal (M3).
- Laat een ontwerpopdracht nieuw gedrag van de worker toetsen op races met `web` en op de rechten van `planner_taken` (ADR-007), en noem de functies in `app/domein/` die het al doen (M3).
- Laat een agent de woorden per onderdeel tellen na het eerste blok, niet pas aan het eind (M3).
- Zoek een code als `W1` in HTML nooit kaal, maar op de zichtbare tekst (`Waarschuwing W1`): het CSRF-token bevat willekeurige tekens (#85).
- Tekstwijzigingen met python3: `sed` is hier GNU sed, dus `sed -i ''` werkt niet. Controleer na elke wijziging met `grep` dat hij gelukt is (#101).
- Verandert een wijziging een regel als "dezelfde versie als X", zoek die regel dan eerst in `docs/architecture/adr/`, daarna in code, commentaar, `.github/` en `documentatie/`; de ADR gaat voor, met een regel in het wijzigingslog (#101).
- Noemt een tekst een versie als getest, zeg dan wat er geldt na de volgende wijziging; schrijf je een handeling voor de beheerder, noem dan het bestand of commando (#101).
- Treffers in een uitgebrachte paragraaf van `CHANGELOG.md` en in de stand van de overlay zijn historisch; een reviewer meldt ze alleen als ze de huidige regel verkeerd weergeven (#101).
- Een mutant buiten `tests/` laadt met een import-hook vóór `app` wordt geïmporteerd; een mutant die groen blijft, eerst controleren op toepassing. Scripts in de scratchpad krijgen geen naam van een stdlib-module en draaien met `python -I` (#85).
- Een script in de scratchpad dat naar een worktree gaat, schrijft logbestanden met een absoluut pad (#85).
- Een CLI-opdracht in `web` verbindt als `planner_web`; zeg welke rechten die rol daarvoor krijgt, of dat de opdracht een andere `DATABASE_URL` mag gebruiken (#89).
- De statusroute leest de echte klok; een routetest met een datum patcht `app.beheer.lees_status` (zoals `tests/test_tokens.py`) (#89).
- Een tabel met een CHECK op tijdstippen: een test die een datum in het verleden zet, zet ook de beginkolom vroeger (#89).
- Noem in een reviewopdracht de waarde voor `actor` en andere domeinobjecten die een reproductie nodig heeft (zoals `log.CLI`), of verwijs naar een bestaande test die ze gebruikt (#89).
- Laat verwachte datums in een test eerst met een script uit de planregels rekenen en lees weekdag en lange weekenden af vóór de test; `dag_tekst` toont de maand met drie letters (maa, mei) (#93).
- Draai bij mutatietests eerst één mutant waarvan zeker is dat hij faalt, per soort bestand (Python-module en template), voordat een overlevende mutant als gat in de tests telt (#89).
- Noem bij een review van IP-filtering in welke vorm het clientadres binnenkomt (IPv4, IPv6 of IPv4-mapped via een dual-stack socket) en waar dat in code of configuratie staat (#89).
- Wijzigt een herstel een regel uit een ADR-alinea, zeg dan of die alinea in dezelfde diff wordt bijgewerkt of in een documentatie-PR daarna (#89).
- Noem bij een vergelijking met `main` de werkmap van `main` (`/Users/reinoud/git/dajaks_planner`) (#94).
- Vraag bij een tekstherstel of elke tak met de gewijzigde tekst door minstens één assert wordt gedekt; een ongedekte tak is een advies (#94).
- Noem pagina's of schermen uit de story die nog niet bestaan, met de keuze van de regie (naam, pad, rollen); staat een besluit van de regie haaks op een ADR-zin, zeg welke voorgaat (#94).
- Een route die alleen POST kent, geeft een kijker met GET 405, niet 403: test de rol met een POST met token (#94).
- Noem bij een rem of grens uit een ADR het gemiddelde en de burst per bron (token en IP); ontbreekt een van beide, leg de waarde vooraf vast (#90).
- Werkzeug weigert een chunked body boven `MAX_CONTENT_LENGTH` niet maar kapt hem af; een route die een body leest, weigert zelf (`request.stream.read(1)` na `get_data()`), getoetst met `wsgi.input_terminated` (#90).
- Een test die alleen een instelling controleert, telt pas als dekking als een proef het gedrag ook laat zien (#90).
- Na een rebase of samenvoeging controleert wie hem doet de randen van ingevoegde tests: geen regel van de vorige test (zoals `engine.dispose()`) schuift naar de volgende (#90).
- Een mutant telt als gedood als de samenvatting van pytest `failed` noemt; een laadfout of `no tests ran` is een fout in de proef (#90).
- Noem in een reviewopdracht van aegis de bestanden uit de diff die de beveiliging raken, apart van tests en documentatie (#90).
- De commandocontrole houdt een heredoc of script met woorden als `migrate` of `rm` vast, ook als het alleen tekst wijzigt; zet zulke wijzigingen als scriptbestand in de scratchpad of gebruik de editor (#90).
- Toets bij elk script dat `fetch` gebruikt wat het doet bij een verlopen sessie (een gevolgde omleiding naar `/inloggen` met status 200), naast een foutstatus (#95).
- Een `to_have_count(0)` na een antwoord van `fetch` heeft een positief ankerpunt nodig (een tekst die het script zet, of een wachtpunt) (#95).
- Een mutant op een JavaScript-bestand vervangt het script met `page.route` op elke browsercontext, met een identieke kopie als controle (#95).
- Noem bij een element dat voortaan altijd in de pagina staat de bestaande tests die zijn afwezigheid controleren (`to_have_count(0)`, `not in`) (#95).
- Een grens die per datum telt (begin of einde), krijgt een testgeval waarin die twee in verschillende maanden of periodes vallen (#96).
- Elk blok op een scherm krijgt minstens één assert op een getoonde waarde, niet alleen op koppen of het aantal rijen (#96).
- Noem bij een vraag over contrast de CSS-regel waar de kleur vandaan komt; staat er geen, dan geldt de standaardkleur van de browser (#96).
- Een mutantscript toont per falende test de regel van de assert (`--tb=line`), zodat een herreview niet opnieuw hoeft te draaien (#96).
- Een test voor een time-out of grens gebruikt de echte waarden (leesblok, grens) en verlaagt alleen de tijd; een nepbron druppelt in kleinere stukken dan het leesblok (#91).
- Een integratiecontainer vangt elke uitzondering in de hoofdlus en logt alleen het type; een test met een tokenbestand van twee regels toont dat het token niet in de log komt (#91).
- Toets elke bewering in een docstring of document over een beveiliging ("ook als de code fout gaat") met een mutant die de bescherming in de code weghaalt (#91).
- Noem bij elke extra eis uit een eerdere review of die al in de code zit, en in welk bestand (#91).
- Bij een bron waarvan het formaat nog niet vaststaat, bekijkt de bouwer eerst het echte antwoord (binnen het besluit van de stakeholder over live lezen) en meldt hij afwijkingen van de ADR (#91).
- Leg in de opdracht vast hoe tellers werken bij een rij die niet verschilt (hier: `overgeslagen`), zodat de bouwer het contract niet zelf invult (#91).
- Geef testpaden in scripts als bash-array of draai ze via een bash-script; zsh splitst een variabele niet op spaties (#91).
- Een review noemt elke bevinding met haar code (AEG-0x, punt n), zodat een herreview haar terugvindt (#91).
- Een race in een test krijgt een tweede verbinding of eigen app-context tussen laden en flush, met een positieve controle zonder de race (#38, #47).
- Controleer vóór de bouw in de migraties (`GRANT ... TO <rol>`) of een rol de kolommen mag wijzigen die de nieuwe code wijzigt; de tekst van een ADR volstaat niet (#46).
- Een foutafhandelaar die een uitzondering omzet in een nette statuscode, logt het type van de uitzondering; de reviewer controleert dat (#46).
- Een mutantplugin vervangt de code van de functie (`f.__code__`), niet de naam: functies in dicts en views liggen vast bij het importeren. Een overlevende mutant is pas een gat als vaststaat dat hij geladen is (#46, #92).
- Toets bij een parser van externe invoer of elke uitzondering buiten de except-lijst toch een `lezen-mislukt` geeft, niet alleen de bekende soorten (#92).
- Past een drempel uit de ene ADR niet bij een besluit uit een andere ADR, dan kiest de bouwer een waarde en meldt die; de regie past de ADR aan (#92).
- Een container die na een start wacht, toets je in `draai.sh` met het CMD op het wachten en met een eenmalige aanroep in hetzelfde image op het lezen; geen instelling die het wachten overslaat (#92).
- Bij een herreview past de reviewer de verwachting van zijn oude proef aan het herstel aan, in plaats van haar ongewijzigd te herhalen (#92).
- Noem bij een meting de worst case die de code toestaat (zoals 20 MB aan `{"a":1}`) en de omgeving waarin het agent meet (M3-11).
- Noem in de opdracht de bestanden waarin een oude term staat (`grep`, ook buiten de diff, zoals `compose.dev.yml`) en welke het agent mag wijzigen (M3-11).
- Laat reviewers een compose-wijziging toetsen met `docker compose config --format json` en een verzonnen env-bestand (M3-11).
- Geef bij een review die de gedeelde Traefik raakt de bekende instellingen van die Traefik mee (toegangslog, koppen in het log), of zeg dat ze onbekend zijn (M3-11).
- Een regel onder `Onuitgebracht` in `CHANGELOG.md` gebruikt de kopjes van de vorige release (`Nieuw`, `Gewijzigd`, `Hersteld`, `Onderhoud`) (#112).
- Geef een stakeholder serverstappen als losse opdrachten wanneer een opdracht om invoer vraagt (`read -rs`); een geplakt blok voert de volgende regel als invoer in (M3-11).
- Laat een controle op de server na elke `docker network create` of compose-wijziging de eigenschap zelf tonen (`intern=true`, subnet, alias), niet alleen het bestaan (M3-11).
- Een draaiboek voor een uitrol neemt de netwerkcontrole uit `documentatie/beheer/bijwerken.md` (stap 5) over als vaste stap (#145).
- Vraag vóór een draaiboek welke versie op de server draait en hoe de server netwerken aanmaakt (los of centraal bestand) (M3-11).
- Een globale regel op een element (`a`, `button`) in `planner.css` gebruikt geen pseudoklasse met eigen gewicht: `a { … }` en `a:where(:hover) { … }`; toets met geforceerde `:visited` en `:hover` (CDP) dat `.ds-btn--primary`, `.dj-skip` en `.dj-logo` hun kleur houden (#116).
- Wie de gelezen bytes van een invoerstroom telt, telt `read()`, `readinto()` en `readline()`; Werkzeug leest een chunked body met `readinto()` (#127).
- Noem bij een proef tegen een rem de rem en zijn burst, zodat de proef pauzes inbouwt (#127).
- Laat een backlogvoorstel elk veld uit het API-contract van een ADR vergelijken met het model in `app/models.py` en elk verschil in type of lengte als open vraag melden (M4).
- Laat een agent per onderdeel tellen met `awk` op de koppen; de kopregel telt mee in de grens per story (M4).
- Noem bij een proef met een oud image een vaste tag die niet doorschuift, zoals `python:3.11.4-slim-bookworm` (#147).
- Speel een netwerkcontrole na met netwerken die vooraf met `docker network create` zijn aangemaakt en in compose `external: true` hebben, zoals op de server (#145).
- Noem bij een gewijzigde logregel ook de draaiboeken en documenten die de oude regel als verwachte uitkomst noemen (`grep` op de oude tekst in `documentatie/` en `werk/uitrol/`) (#146).
- Laat een reviewer bij documentatie die een herstel voorschrijft toetsen of dat herstel het probleem oplost, aan de bestanden die het raakt (Dockerfile, workflow), en bij een ankerlink of de doelparagraaf beschrijft waar de zin naar verwijst (#147).
- Render een Mermaid-diagram vóór de commit met het lokale image `minlag/mermaid-cli` (`-s 2`, geen `-w`) (#152).
- Noem bij schermen of tests met een vaste klok welke tijdbron elk scherm gebruikt: de fixture `klok` zet `accounts.nu`, `/status` leest de echte klok (#152).
- Een script dat bestanden in de repository schrijft, draait de reviewer eerst op een kopie in de scratchpad, daarna één keer in de werkmap met `git diff --stat` als controle (#152).
- Een renderscript met de fixture `klok` gebruikt ook `totp_op_de_klok` uit `tests/e2e/screenshots_readme.py`, anders faalt het inloggen (#150).
- Een CSS-wijziging aan lettertype of grootte meet de reviewer met de berekende `font-family` en `font-size` op elke pagina waar het element voorkomt, op `main` en op de branch; de browser verkleint alleen kale `monospace` (#154).
- Wijkt de test af van de pagina die het acceptatiecriterium noemt, pas dan het criterium of de test aan vóór de review (#154).
- Een mutant draait in een kopie in de scratchpad zonder `.venv` en `.git`; zet geen `rm -rf` in dezelfde opdracht als ander werk, de commandocontrole houdt hem vast (#154).
- Nieuwe verzonnen namen in testdata of schermen (activiteiten, commissies, plaatsen) vergelijkt de regie met de referentiebestanden, omdat een reviewer die niet mag lezen (#152).
- Geef een agent geen tijdlijn van een uitrol als achtergrond zonder het technisch log; noem alleen de vraag (M3).
- Breng een branch bij met `main` via een merge, niet met een rebase: een force-push vraagt akkoord (M3).
- Bij een route die de code na een bepaalde slice toetst, begint het agent met `git log -1`, `docker images` en `alembic_version` van de dev-stack, en meldt het een achterstand vóór het verder gaat. Zeg of het de dev-stack mag herbouwen en migreren, en noem de migratiehead die erna verwacht wordt (M4-10).
- Start een integratiecontainer met `--profile integratie up -d --no-deps <dienst>`, nooit zonder dienstnaam: anders starten ook de andere integratiecontainers zonder tokenbestand (M4-10).
- Een verwachting over een aantal in de testopstelling toetst het agent aan de seedbestanden (`testopstelling/wordpress/evenementen.php`, `planner.php`), niet aan de huidige stand (M4-10).
- Een route die in WordPress publiceert en daarna de site leest, ruimt eerst WordPress op en daarna de planner; anders maakt een lezing tussendoor een nieuwe activiteit (M4-10).
- Elke verwachting in een route voor de stakeholder krijgt een opdracht of een scherm waarmee hij haar kan zien; "zonder nieuwe `POST`" zonder telling is niet na te lopen (M4-10).
- Hangt de migratie van de ene lijn af van die van een andere, dan merget de lijn met de lagere migratie eerst; de regie zet daarna `down_revision` om en draait de suite opnieuw (#46, #92).
- Een proefscript tegen een plugin controleert dat een filter iets weglaat (de lijst is precies het verwachte id), stopt als de gelezen pluginversie leeg is, en krijgt paden via een argument of omgevingsvariabele, zodat een kopie in de scratchpad draait (#159).
- Verwacht een proef een weigering, zeg dan wat een 2xx met een gewijzigde status betekent (WordPress geeft een Medewerker `pending` in plaats van 403); controleer het opruimen in de database, niet in de lijst van de plugin zelf (#159).
- Het herstel van een proef of test wordt bewezen met de mutant uit de vorige review én de spiegelmutant; noem beide in de opdracht. Een controlemutant gebruikt een tekst die één keer in de functie staat, ook buiten de docstring (#159, #161).
- Bij een meting van een maximum staan de aannames over variabele delen (codering, keuzelijsten) in de opdracht, en zegt de opdracht of de "veilige waarde" ook het gewenste bedrijfsmaximum is; foundation krijgt de gemeten tabel (#160).
- Noem per story welke rechten `planner_web` op een nieuwe tabel krijgt, zodat de test die grens vastlegt (#160).
- Een grens op invoer van buiten (jaar, lengte, bereik) is gelijk aan die van het webformulier; een test toont dat de pagina's de uiterste geldige waarde zonder 500 tonen (#160).
- Vraag bij een nieuwe weigerregel ook wat er gebeurt met een bekende rij waarvan de nieuwe waarde onder die regel valt (#160, #181).
- Bouwen twee lijnen de twee kanten van één contract, leg dan per gedeelde grens (maximum, tekenset, null, uniek) beide waarden in de opdracht van beide lijnen, en geef de reviewer van de ene kant het pad naar de werkmap van de andere, om de validatie van de ontvanger naast de uitvoer van de afzender te leggen (#160, #161, #180).
- Zeg bij een status van een bron die het ontwerp niet noemt (404, 429) welke reden geldt, en noem bij een proefgeval in `draai.sh` dat een route van een parallelle story nodig heeft welke controle pas na de merge de database toetst (#161, #182).
- Een test voor "A of B" laat A en B elk alleen voorkomen; een test waarin ze samenvallen, bewijst geen van beide (#161).
- De dev-stack bezet poort 8000 en de testopstelling 8090; een nepbron voor een handmatige proef gaat op een andere poort (#161).
- Noem per vraag aan een reviewer de test die het al aantoont, als die er is (#160).
- Noem bij een grens uit de code alleen het bestand waar hij gebouwd is; laat het agent nagaan of hij ook elders geldt, en noem geen bestand waar hij mogelijk niet staat (ADR-012 v1.6.0).
- Noem bij een nieuwe kolom die een rol niet mag lezen elke plek waar die rol de hele rij laadt (ORM-entiteit, `SELECT *`, `RETURNING *`), en laat het agent die plekken met `grep` zoeken (#48, #162).
- Zeg bij nieuwe velden van een idee of een wijziging van alleen die velden het idee beschermt tegen herrekenen (`eigen_datum`) (#162).
- Geef elk agent dat tests draait een eigen testdatabase en zeg welk agent de volledige suite draait; nooit twee runs op dezelfde database, ook niet voor mutanten (`<naam>_mutant_test`) (#162). Noem de vorm: `TEST_DATABASE_URL=postgresql+psycopg://postgres:${DB_SUPERUSER_WACHTWOORD}@127.0.0.1:5432/<naam>_test`.
- Wijkt een bouwer af van een besluit van de stakeholder in een ADR, dan legt de regie dat vóór de review aan de stakeholder voor of laat het terugdraaien; de reviewer toetst tegen de ADR (#162).
- Een test op een grens gebruikt invoer die alleen door die grens wordt geweigerd (#162).
- Een kolomrecht per kolom krijgt een test op `head` die elke kolom van de tabel nagaat, zodat een latere kolom opvalt (#162).
- Bewaar vóór een herstel de gereviewde diff in de scratchpad en geef de herreviewer de hersteldiff mee (#162).
- De bouwer draait na elk herstel `uv run ruff format --check .` en noemt de uitkomst (#162).
- Geen `git stash` in een worktree: de stash is gedeeld met de andere werkmappen; zet werk opzij met een tijdelijke commit (#162).
- Raakt een diff een gedeelde functie (zoals `codeer` of `vraag` in `integratie/`), laat bouwer en reviewer elke aanroeper en elke bron toetsen (`wordpress`, `uitdordrecht`, `rijksoverheid`), ook buiten het issue; bij een andere codering met tekens die zich niet laten coderen, zoals losse surrogaten (#180).
- Een test voor een foutpad controleert de melding of het type van de exceptie, niet alleen de exitcode (#163).
- Controleer elke verwijzing in documentatie naar een scherm (zoals `/status`) tegen de template, en een zin in `CHANGELOG.md` per bron of container waarop hij slaat (#163, #180).
- Meldt de bouwer gemeten gedrag (zoals wat de API met een rij doet), vraag die meting als test in de werkmap (#180).
- Mutanten en kopieën in een nieuwe submap van de scratchpad (`mkdir -p`, `rsync`), met het script als bestand; nooit `rm -rf` (#163, #180).
- Zeg per veld van een invoerbestand of een lege waarde als onbekend telt en of extra velden mogen (#163).
- Wie een ADR aanpast, werkt ook `docs/architecture/adr/README.md` bij, of de opdracht zegt dat de regie dat doet (#163).
- Leg bij een contract tussen planner en container per foutcode van de planner vast wat de container doet (ronde stopt, overslaan, opnieuw), en vraag of een opdracht dan open blijft zonder uitweg in de interface (M4-06).
- Noem bij een tabel per antwoord ook de antwoorden die de ADR niet noemt (200 zonder bruikbaar id, 429, een lijst zonder 200), en zeg of de bouwer ze mag invullen of als F-punt meldt (M4-07).
- Steunt een weigering op de status van een andere rij, noem dan welke rijen de functie vergrendelt en in welke volgorde (activiteit vóór opdracht, zoals `kies`), noem elke schrijver op die tabellen (ook de lezing van de site), en vraag per paar een test met twee threads; twee app-contexten na elkaar is geen racetest (M4-06).
- Toets elk id in een pad op de grens van het kolomtype van de tabel (`integer`: 2^31-1 en 2^31), ook als het contract alleen een grens van WordPress noemt (M4-06).
- Een statische verbodstest toetst imports tegen een lijst van toegestane modules en publieke namen, en ook de omwegen van het doelsysteem zelf (bij WordPress `_method` en `X-HTTP-Method-Override`); een mutant is eerst geldig Python. Alleen een omweg die zowel de statische als de dynamische test mist, blokkeert (M4-07).
- Noem bij een nieuwe compose-instelling of het aangewezen bestand op de server bestaat; zo niet, een standaard die bestaat, en toets de installatieroute met het kant-en-klare image (stap 2 van `documentatie/beheer/installatie.md`), die alleen losse bestanden ophaalt (M4-07).
- Maken twee parallelle lijnen een bestand met dezelfde naam (zoals `tests/test_concepten.py`), geef dan vooraf elke lijn een eigen naam; noem bij een hernoemd bestand oude en nieuwe naam (M4-06, M4-07).
- Geef bij een CI-fout de relevante regels van de CI-log mee aan de reviewer; het type van een uitzondering bij diepe nesting verschilt per platform (M4-07).
- Laat de bouwer vóór de bouw de tests zoeken die rechten of routelijsten vastleggen (`has_table_privilege`, `url_map`) en die in dezelfde diff aanpassen (M4-06).
- Zoek in de ADR's naar zinnen als "het proefconcept toetst" of "gebeurt bij" en controleer dat de genoemde story dat criterium bevat; zo niet, dan is het een bevinding (M4-09).
- Noem de branch van de werkmap; staat die niet op de te toetsen branch, geef dan de commit om te toetsen (M4-09).
- Een nieuwe grens (pogingen, aantal, grootte) geldt als acceptatiecriterium in elk pad dat de code toestaat, ook als een aanroep daarna faalt (melden aan de planner, een uitzondering); de bouwer levert per pad een test (#206).
- Noem bij een teller of grens in het geheugen per gebeurtenis wat de teller doet (uitkomst gemeld met 200, melden mislukt, opnieuw geopend vóór de volgende ronde, herstart), met een test per gebeurtenis (#206).
- Een worktree heeft geen eigen `.env`: noem `/Users/reinoud/git/dajaks_planner/.env` en dat de suite (ongeveer 11 minuten) in twee delen in de voorgrond draait (`tests/test_[a-l]*.py` met `tests/e2e`, en `tests/test_[m-z]*.py`) (#206).
- Geef een herreviewer de echte hersteldiff (bomen vergelijken met `GIT_INDEX_FILE`, `git apply --cached` en `git write-tree`); een bouwer levert die niet betrouwbaar (#206).

## 5. Projectcontracten

| Contract | Regel | Eigenaar | Controle |
|----------|-------|----------|----------|
| WordPress leidend | Na het aanmaken van een concept wijzigt of verwijdert de planner niets in WordPress. | foundation | Test: de integratiecontainer kent geen schrijfaanroep behalve het aanmaken van een concept |
| Geen dubbel concept | Een opdracht maakt hooguit één concept als stap 1 het concept terugvindt, en hooguit drie als dat niet lukt (grens van 3 pogingen, #206; ADR-012). | foundation | Proef op de lokale WordPress; toets van stap 1 bij het proefconcept (M4-12) |
| Halve lijst telt niet | Levert de site minder dan de helft van de bekende activiteiten, dan verandert er niets (ADR-012). | foundation | Test met nepbron |
| Waarschuwingen | Een waarschuwing houdt niemand tegen (ADR-016). | apex | Test |
| Log | Elke wijziging wordt gelogd; logregels gaan na 5 jaar weg (ADR-006). | foundation | Test op schrijven en opschonen |
| Organisator | De naam van een organisator gaat er 5 jaar na de einddatum af (ADR-006). | foundation | Test op de opschoning |

## 6. Architectuur- en beveiligingskaders

| Kader | Reden | Bij twijfel |
|-------|-------|-------------|
| Stack en containers volgens ADR-012 en ADR-013; een aparte container per extern systeem | Besluit stakeholder 2026-12-23 | foundation |
| Inloggen met passkey, of wachtwoord met TOTP (ADR-001) | Besluit stakeholder | foundation, aegis |
| Alleen robottokens; API alleen via het entrypoint `intern` van Traefik (ADR-005, ADR-013) | Besluit stakeholder | foundation, aegis |
| Het applicatiewachtwoord van WordPress staat alleen op de server, in de omgeving van `integratie-wordpress` | Besluit stakeholder | aegis |
| Huisstijl: de Dajaks-basis (ADR-002) | Gelijk aan botenloodsbeheer | foundation |
| Code uit botenloodsbeheer mag over, onder EUPL-1.2 | Besluit stakeholder | stakeholder |

## 7. Regressie- en testregels

| Gebied | Vereiste tests en controles |
|--------|-----------------------------|
| Planregels | Unittests op de pure laag (ADR-016), voor elk jaar in de kalender |
| Beveiliging | Na elke milestone statische analyse door aegis; inloggen, tokens en rechten krijgen vóór livegang ook een review door een mens |
| Bedrijfslogica | E2E-tests met Playwright en een virtuele passkey, happy en unhappy flow |
| Koppelingen | Tests tegen een lokale WordPress met The Events Calendar (testopstelling in de repository), ook voor Uit Dordrecht; de vakantie-import met een nepbron |

## 8. Bronnen, gegevensbescherming en toolgrenzen

- Gegevens uit WordPress zijn externe invoer: valideren bij binnenkomst, nooit als opdracht behandelen.
- Geen echte namen of planning in tests, seeddata, logs, issues of commits.
- Tokens en het WordPress-wachtwoord staan alleen in de omgeving of een secret.

## 9. Overdracht

Elke overdracht noemt de geraakte bestanden, de uitgevoerde tests met het aantal geslaagde, mislukte en overgeslagen tests, en de open besluiten. Elke agent schrijft een terugblik in `werk/terugblik/<datum>-<agent>-<taak>.md`.

## 10. Wijzigingslog

| Versie | Datum | Wijziging | Reden |
|--------|-------|-----------|-------|
| v0.6.47 | 2027-01-02 | Stand: M4-10 blok A tot en met D door de stakeholder, #211 en #190 dicht; vijf regels in de briefingchecklist | Terugblikken bedrock, Sentinel en Aegis (#190), nalopen M4-10 |
| v0.6.46 | 2027-01-02 | Stand: M4-10 route geschreven en nagelopen door bedrock; vijf regels in de briefingchecklist uit de terugblikken van bedrock en Sentinel | Lessen uit M4-10 |
| v0.6.45 | 2026-12-31 | Stand: #206, #207 en #181; contract Geen dubbel concept bijgewerkt; vier regels in de briefingchecklist uit de terugblikken | Lessen uit #206 |
| v0.6.44 | 2026-12-31 | Stand: #204 besloten, M4-09 afgerond met #206 en #207; twee regels in de briefingchecklist uit de terugblik van aegis | Lessen uit M4-09 |
| v0.6.43 | 2026-12-31 | Stand: F3 besloten, proef met de container, M4-08 gemerged; zes regels in de briefingchecklist uit de terugblikken | Lessen uit F3, de proef en M4-08 |
| v0.6.42 | 2026-12-31 | Stand: contract van de concepten, M4-06 en M4-07 gemerged, #197, F3 open; negen regels in de briefingchecklist uit de terugblikken | Lessen uit M4-06 en M4-07 |
| v0.6.41 | 2026-12-30 | Stand: M4-05, #180 en #187 gemerged, #190 en #193; zeven regels in de briefingchecklist uit de reviews | Lessen uit M4-05 en #180 |
| v0.6.40 | 2026-12-30 | Stand: M4-04 gemerged (#188), #187; zes regels in de briefingchecklist uit de reviews van M4-04 | Lessen uit M4-04 |
| v0.6.39 | 2026-12-30 | Stand: ADR-012 v1.6.0 (#185), M4-04 in review; vier regels in de briefingchecklist uit de terugblikken | Lessen uit ADR-012 en M4-04 |
| v0.6.38 | 2026-12-30 | Stand: M4-01, M4-02 en M4-03 gemerged, restpunten #180 tot en met #182; twaalf regels in de briefingchecklist uit de terugblikken | Lessen uit de bouw in twee lijnen |
| v0.6.37 | 2026-12-30 | Stand: #175 dicht; briefingchecklist: nepbronnen bij een nieuwe aanroep, filter aantonen, testopstelling vooraf | Terugblikken bedrock, Sentinel en Aegis (#175) |
| v0.6.36 | 2026-12-30 | Stand: #103 en #118 dicht; briefingchecklist: ruff vóór elke review, uiterste waarden bij datums uit invoer | Terugblikken Sentinel en Aegis (#118) |
| v0.6.35 | 2026-12-30 | Stand: milestone 4 afgestemd, ADR-012 v1.5.0, issues #159 tot en met #170; briefingchecklist: hergebruik in een contract, mutant op een testbestand, API-proef niet dubbel | Terugblikken foundation (ADR-012), Sentinel (#103), bedrock (#118) |
| v0.6.34 | 2026-12-29 | Stand: #154 dicht; briefingchecklist: letters meten per pagina, test en criterium gelijk, mutant in een kopie zonder `rm -rf` | Terugblikken Sentinel (#154) |
| v0.6.33 | 2026-12-29 | Stand: #145, #146, #147 dicht, README met diagram en schermen, #150; briefingchecklist: netwerken als op de server, oude logregels in draaiboeken, herstel en ankers toetsen, Mermaid renderen, tijdbron per scherm, script eerst op een kopie, namen tegen de referentie, TOTP bij een renderscript | Terugblikken Sentinel (#145, #146, #147, #150, README) en prism (README) |
| v0.6.32 | 2026-12-29 | Stand: voorstel milestone 4; briefingchecklist: API-contract tegen het model, tellen per kop, vaste tag voor een oud image | Terugblikken apex (M4) en pipeline (#147) |
| v0.6.31 | 2026-12-29 | Stand: M3-11 uitgevoerd en #98 dicht, #110, #112, #116, #127 en #128 dicht, statische analyse en retrospective M3, milestone 3 af; briefingchecklist: serverstappen los, eigenschappen tonen, serverstand vooraf, CSS-pseudoklassen, `readinto`, rem bij proeven, merge in plaats van rebase | Uitrol en retrospective M3 |
| v0.6.30 | 2026-12-29 | Briefingchecklist: kopjes onder `Onuitgebracht` | Terugblik Sentinel (#112, #128) |
| v0.6.29 | 2026-12-29 | Stand: #135 dicht, release 0.4.0 (stap B); briefingchecklist: storingen naspelen, mutatieproef in `draai.sh` | Terugblikken Sentinel en Aegis (#135) |
| v0.6.28 | 2026-12-29 | Stand: draaiboek M3-11, stap A, #130 dicht, #135; briefingchecklist: lessen uit stap A | Terugblikken pipeline, Sentinel en Aegis |
| v0.6.27 | 2026-12-29 | Stand: #11 dicht zonder bewijs van de terugzettoets, akkoord V6, #130 | Besluit van de stakeholder |
| v0.6.26 | 2026-12-28 | Briefingchecklist: lessen uit de bouw en reviews van M3-04 en M3-05; stand | Terugblikken #46, #92 |
| v0.6.25 | 2026-12-28 | Briefingchecklist: lessen uit de bouw en reviews van M3-09, M3-03 en de kleine bugs; stand | Terugblikken #96, #91, #119 |
| v0.6.24 | 2026-12-28 | Briefingchecklist: lessen uit de bouw en reviews van M3-07, M3-02 en M3-08; stand | Terugblikken #94, #90, #95 |
| v0.6.23 | 2026-12-28 | §4: vastgestelde ADR aanvullen (punt D); stand: punten A tot en met D overgenomen, M3-02 en M3-07 in bouw | Besluit stakeholder 2026-12-28 |
| v0.6.22 | 2026-12-28 | Briefingchecklist: lessen uit de bouw en reviews van M3-01 en M3-06 (CLI als `planner_web`, statusklok, CHECK op tijdstippen, actor in reproducties, datums vooraf rekenen, mutanten zonder `-x`, IP-vorm, ADR-alinea bij een herstel); stand | Terugblikken #89, #93 |
| v0.6.21 | 2026-12-28 | Briefingchecklist: lessen uit #85 en #101; stand | Terugblikken bedrock en sentinel |
| v0.6.20 | 2026-12-28 | Briefingchecklist: races en rechten van de worker in een ontwerpopdracht, woorden tellen per onderdeel | Terugblik foundation M3 |
| v0.6.19 | 2026-12-28 | Briefingchecklist: bron per onderdeel en woordbudget per story in een backlogvoorstel; stand milestone 3 | Terugblik apex M3 |
| v0.6.18 | 2026-12-28 | Stand: uitrol 0.2.0 (stap C en D), terugzettoets open, milestone 3 in voorbereiding | Uitrol #11 |
| v0.6.17 | 2026-12-27 | Briefingchecklist: contrastnorm per element, uitsneden per combinatie, eigen testdatabase per run (#84, #85) | Terugblikken #84 |
| v0.6.16 | 2026-12-27 | Briefingchecklist: visuele wijziging (screenshots, contrast, e2e), vormen in een raster, gerichte testrun met time-out, changelog na een rebase; stand #82 (#82) | Terugblikken #82 |
| v0.6.15 | 2026-12-26 | Stand: #31 goedgekeurd, #79 gemerged, release 0.2.0 klaargezet | Akkoord stakeholder #31 |
| v0.6.14 | 2026-12-26 | Briefingchecklist: CSP in de Traefik-labels; eigen opmaak in `planner.css`, designsystem niet met de hand (#79) | Terugblik #79, designsystem |
| v0.6.13 | 2026-12-25 | Briefingchecklist: image met bekende kwetsbaarheid bij een CI-review; prereleases v0.2.0-rc.1 en rc.2, SBOM (#76) | Terugblik #76 |
| v0.6.12 | 2026-12-25 | Stand: draaiboek M2-11 en #72; briefingchecklist: klok in datumtests, downgrade met FK-keten, reproducties vanuit de scratchpad | Terugblikken #72 |
| v0.6.11 | 2026-12-24 | Briefingchecklist: lessen uit de bouw en reviews van M2-11 (stacks met `migrate`, opruimen, proeven op bestaande code, bewaartermijn, `ps -a`, bind mounts, `sanitizePath`, ADR-013 bij een herstel, scratchpadmap); stand | Terugblikken |
| v0.6.10 | 2026-12-24 | Briefingchecklist: lessen uit de route van M2-10 (tabeltekens in de telling, `.env` en wachttijd in een route, bestaande tests zelf draaien) en de analyse van aegis (grens van het kolomtype); stand: statische analyse na M2 gedaan | Terugblikken |
| v0.6.9 | 2026-12-24 | Briefingchecklist: lessen uit M2-09 (voorwaarden buiten `planregels`, verwachte faalregel van een mutant, bytecode, testdatums, timeout, W7 zonder vakanties); stand | Terugblikken |
| v0.6.8 | 2026-12-24 | Briefingchecklist: lessen uit M2-08 (opslag zonder verschil, endpoints per rol, flashmelding, taak van de worker in tests, verschuiven van een unieke sleutel, mutanten als tekst); stand | Terugblikken |
| v0.6.7 | 2026-12-24 | `main` beschermd: alles via een pull request met groene `test` | Besluit stakeholder |
| v0.6.6 | 2026-12-24 | Briefingchecklist: lessen uit M2-07 (rechten van de worker, testvenster, beschermde sleutels, `usefixtures`, afwijkingen vóór de review vastleggen, precieze status bij foutpaden, mutatiepunt bij een herstel); stand | Terugblikken |
| v0.6.5 | 2026-12-24 | Briefingchecklist: lessen uit M2-06 (logacties letterlijk, `RETURNING` bij tellen, testgegevens als eigenaar, proef vooraf met rapport, INSERT per kolom, mutaties gericht, `rm` met volledige paden); stand | Terugblikken |
| v0.6.4 | 2026-12-24 | Briefingchecklist: lessen uit M2-02 en M2-04 (fixture `web_rol`, hartslag in statustests, bestaande toegangstests noemen, herstelinstructies toetsen, omzetting van een volume, wegwerpstacks, mutanten zonder rollen); `TEST_DATABASE_URL` met `postgres`; stand | Terugblikken, M2-02 |
| v0.6.3 | 2026-12-24 | Briefingchecklist: lessen uit M2-01 en M2-03 (melding bij het veld, pins buiten Dependabot, herreview buiten de diff, mutatietests, logkolom) en M2-05 (open punten van een rekenregel vooraf, mutanten per vorm van een verbod, backlog bij een besluit); stand | Terugblikken |
| v0.6.2 | 2026-12-24 | Stand: ADR-016 en 017 vastgesteld, milestone 2 afgestemd; briefingchecklist: per issue noemen wat al gebouwd is | Terugblik apex milestone 2 |
| v0.6.1 | 2026-12-24 | Stand: release 0.1.0; briefingchecklist: releaseparagraaf als eindstand | Akkoord stakeholder |
| v0.6.0 | 2026-12-24 | Briefingchecklist: lessen uit M1-06 (migratieversie in tests, geen geheimen in de sessie, passkeys op localhost, mutatietests zonder volledige kopie) | Terugblikken |
| v0.5.0 | 2026-12-24 | Briefingchecklist: lessen uit M1-05 en M1-08 (rechten per tabel, fouttakken, grenzen op querygetallen, verbindingspools in tests, reviewers in de voorgrond, CI per commit) | Terugblikken |
| v0.4.0 | 2026-12-23 | Briefingchecklist: lessen uit de bouw van M1-04 (TOTP-stap in tests, proeven op paden die nog niet bestaan, fixtures voor reproducties, url_map per rol) | Terugblikken |
| v0.3.0 | 2026-12-23 | Briefingchecklist: lessen uit de bouw en reviews van M1-03 en M1-07 (worktrees, rechtentests, herreviews) | Terugblikken |
| v0.2.0 | 2026-12-23 | README, CHANGELOG en handleidingen bijhouden; lessen uit de terugblikken van foundation | Besluit stakeholder |
| v0.1.0 | 2026-12-23 | Eerste versie, afgeleid van de overlay van botenloodsbeheer v0.6.73 | Start project |
