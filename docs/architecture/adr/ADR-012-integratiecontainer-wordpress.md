# ADR-012 Integratiecontainer WordPress

**Status:** Vastgesteld op 2026-12-28 (milestone 3, V3): het eigen image zonder applicatiecode, de **Grenzen** en de **Testopstelling**. Vastgesteld op 2026-12-30 (milestone 4, V1): **Containers en netwerken**, **Aanroepen naar de planner** en **Lezen**. Vastgesteld op 2026-12-30 na de proeven van M4-01: **Concepten** en **Concept dat blijft liggen**. Open: een bekende activiteit die buiten het venster verschuift (#181)
**Datum:** 2026-12-23
**Versie:** v1.6.9
**Bron:** afgeleid van botenloodsbeheer ADR-012 v1.14.0; besluiten van de stakeholder van 2026-12-23 en 2026-12-30 (`werk/backlog/milestone-4-wordpress.md` §7, V1 tot en met V10; #164 en #165); proeven van M4-01 (`werk/review/2026-12-30-leon-m4-01-proeven.md`); lessen uit het prototype

## Context

De activiteiten van de vereniging staan op dajaks.nl in The Events Calendar. De planner leest die site en zet er nieuwe concepten klaar. De stakeholder besloot:

- een aparte container per extern systeem, de enige die het applicatiewachtwoord kent;
- de planner maakt alleen nieuwe concepten; daarna is WordPress leidend en wijzigt of verwijdert de planner daar niets;
- een WordPress-account met de rol Medewerker (Contributor), dat niet kan publiceren;
- geen dubbel concept: elke opdracht heeft een vast kenmerk en het concept de slug `planner-<kenmerk>`;
- testvolgorde: lokale WordPress, dan alleen lezen op dajaks.nl, dan één proefconcept, dan de knop voor beheerders.

Uit het prototype bleek: bijwerken via de API van The Events Calendar kan velden terugzetten die niet zijn meegestuurd; categorieën en tags zonder evenementen komen alleen met `hide_empty=0`; titel en omschrijving moeten als HTML gecodeerd worden; een omleiding volgen kan het wachtwoord naar een ander adres sturen; het niveau staat als aantal kano-tekens (🛶) vooraan in de titel.

## Besluit

**Containers en netwerken.** `api` draait het applicatie-image met `DIENST=api` en alleen de blueprint `/api/v1`, met de databaserol `planner_api`. `integratie-wordpress` is een eigen image zonder applicatiecode en zonder databaserol. Hij staat op `koppeling` en `buiten` en bereikt `api` alleen via het interne entrypoint van Traefik (ADR-013). Met `BRON=wordpress`; hetzelfde image draait met een andere `BRON` de containers van ADR-017.

**Aanroepen naar de planner.** Deze tabel is het contract waartegen de planner (M4-02, M4-06) en de container (M4-03, M4-07) bouwen. `app/api/openapi.yaml` neemt hem over in M4-02; een test vergelijkt dat bestand met de routes. Paden staan onder `/api/v1`. Elke aanroep kan ook de algemene antwoorden geven: 401 (token ongeldig of adres niet in de whitelist), 403 (recht ontbreekt), 404 (onbekend pad of niet via Traefik), 413 (body boven 2 MiB, `MAX_BODY`) en 429 (van Traefik). Een fout heeft de vorm `{"fout"}` zonder reden; een 500 is altijd een fout in de planner.

| Aanroep | Recht (ADR-005) | Invoer | Antwoord | Eigen foutcodes |
|---------|-----------------|--------|----------|-----------------|
| `GET /ik` | elk geldig token | geen | 200 `{"token", "rechten", "verloopt_op"}` | geen |
| `GET /site/leesverzoek` | `site:importeren` | geen | 200 `{"aangevraagd": true}` en het verzoek is daarmee opgehaald, of `{"aangevraagd": false}` | geen |
| `PUT /site/activiteiten` | `site:importeren` | `{"van", "tot", "activiteiten", "keuzelijsten"}`, zie hieronder | 200 `{"ontvangen", "nieuw", "bijgewerkt", "gepubliceerd", "verdwenen", "ongeldig"}`, en een run in `taakrun` (taak `lezen_wordpress`) | 409 bij de veiligheidsgrens of een lopende lezing; 422 bij een ongeldige vorm of te veel activiteiten |
| `POST /bronnen/wordpress/lezen-mislukt` | `site:importeren` | `{"reden"}`: `site_onbereikbaar`, `site_geweigerd`, `site_onleesbaar` of `site_leeg` | 201 `{}` en een mislukte run in `taakrun` | 422 bij een andere reden |
| `GET /site/concepten` | `concepten:verwerken` | geen | 200 `[{"id", "kenmerk", "titel", "niveau", "beschrijving", "start", "eind", "hele_dag", "categorieen", "tags", "locatie", "organisator"}]`, alleen open opdrachten | geen |
| `POST /site/concepten/<id>/resultaat` | `concepten:verwerken` | `{"uitkomst": "gelukt", "wp_id"}` of `{"uitkomst": "mislukt"` of `"onzeker", "reden"}`; reden `site_onbereikbaar`, `site_geweigerd` of `site_onleesbaar` | 200 `{}` | 404 als de opdracht niet bestaat of niet open is; 422 bij een andere vorm |

De invoer van `PUT /site/activiteiten`:

| Veld | Vorm |
|------|------|
| `van`, `tot` | Datum `JJJJ-MM-DD`; `van` niet na `tot` |
| `activiteiten` | Lijst van 0 tot en met 2000 activiteiten (zie **Grens van de lezing**) |
| activiteit | `wp_id` (geheel getal vanaf 1, uniek in de aanroep), `titel` (platte tekst, 1 tot 100 tekens), `niveau` (0 tot 3), `start` en `eind` (`JJJJ-MM-DDTHH:MM`, lokale tijd Europe/Amsterdam, jaar 2000 tot en met 2100, eind niet vóór start), `hele_dag` (boolean), `beschrijving` (platte tekst, hooguit 2000 tekens), `locatie` en `organisator` (`wp_id` of `null`), `categorieen` en `tags` (lijsten van `wp_id`, elk hooguit 1000; een langere lijst maakt de activiteit ongeldig), `link` (begint met `https://`, hooguit 500 tekens, of `null`) |
| `keuzelijsten` | `{"categorieen", "tags", "locaties", "organisatoren"}`, elk `[{"wp_id", "naam"}]` met hooguit 1000 keuzes (`MAX_KEUZES`, gelijk in API en container), `wp_id` uniek per lijst, naam platte tekst van 1 tot 100 tekens |

De container decodeert HTML, haalt de kano-tekens uit de titel en kort titel en beschrijving in tot de grens. Een link die niet met `https://` begint of langer is dan 500 tekens, stuurt hij als `null`. Een activiteit met een ongeldige vorm telt als ongeldig en de rest gaat door; heeft ze een geldig `wp_id`, dan telt ze niet als verdwenen. Een begindatum buiten het venster `van` tot en met `tot` telt ook als ongeldig, zodat een nieuwe activiteit buiten het venster niet buiten de vergelijking en de opschoning blijft (herstel AEG-01, M4-02). De grens van 2000 tot en met 2100 geldt alleen voor `start` en `eind` van een activiteit; `van` en `tot` hebben alleen de vorm `JJJJ-MM-DD`. Een ongeldige vorm van het geheel of van een keuzelijst geeft 422, en een keuzelijst met meer dan 1000 keuzes ook. Komen er meer dan 1000 keuzes van de site, dan meldt de container `site_onleesbaar` en stuurt hij niets.

`GET /site/concepten` levert de keuzes als `wp_id`. Een `wp_id` die niet meer in de keuzelijst staat, laat de API weg. Bij een les van een cursus of training staat "les 2 van 4" al in de titel; de container zet alleen de kano-tekens ervoor.

**Contract van de concepten.** Uitwerking van de twee aanroepen hierboven voor M4-06 (#164) en M4-07 (#165); beide kanten houden dezelfde grenzen aan.

| Veld of regel | Vorm |
|---------------|------|
| Lijst | Hooguit 100 open opdrachten per aanroep (`MAX_OPDRACHTEN`, gelijk in API en container), oudste `id` eerst; de rest komt in een volgende ronde |
| `id` | Geheel getal vanaf 1, het id van de opdracht |
| `kenmerk` | Precies 16 tekens `0-9a-f` |
| `titel` | Platte tekst, 1 tot 120 afdrukbare tekens: de naam van de activiteit, bij een les gevolgd door `, les <n> van 4`; zonder kano-tekens |
| `niveau` | Geheel getal 0 tot 3 |
| `beschrijving` | Platte tekst, 0 tot 2000 tekens zonder stuurtekens, regeleinden als `\n` |
| `start`, `eind` | `JJJJ-MM-DDTHH:MM`, lokale tijd Europe/Amsterdam. Een les: de lesdatum met begin en eind van de activiteit. Een hele dag (`hele_dag` waar): `start` is de begindatum met `00:00`, `eind` de einddatum met `23:59` |
| `hele_dag` | Boolean: waar als de activiteit geen begin- en eindtijd heeft |
| `categorieen`, `tags` | Lijsten van `wp_id` (geheel getal vanaf 1), elk hooguit 1000, alleen ids die in de keuzelijst staan |
| `locatie`, `organisator` | `wp_id` uit de keuzelijst, of `null` |
| Resultaat: invoer | Precies `{"uitkomst": "gelukt", "wp_id": <1 tot 2^63-1>}` of precies `{"uitkomst": "mislukt" of "onzeker", "reden": <reden>}`; een ander veld geeft 422. Een `id` in het pad boven 2^31-1 (de grens van de kolom) geeft 404. De API toetst eerst de body (422) en daarna of de opdracht bestaat en open is (404) |
| Resultaat: effect | `gelukt` bewaart het `wp_id` bij de opdracht; `mislukt` en `onzeker` bewaren uitkomst en reden. Elk resultaat sluit de opdracht en schrijft een logregel zonder titel of beschrijving. De status van de activiteit blijft concept. Hoort het `wp_id` van een `gelukt` al bij een andere opdracht of activiteit, dan sluit de API de opdracht als `onzeker` met reden `site_onleesbaar`, bewaart ze het `wp_id` niet en antwoordt ze 200; een beheerder kijkt het na. Zo staat de wachtrij nooit vast op één opdracht. Het resultaat neemt hetzelfde slot als de lezing, zodat die twee geen dubbel `wp_id` kunnen opleveren (besluit regie, AEG-01 van M4-06) |

De container vraagt de opdrachten elke minuut op, na het leesverzoek, en alleen met `WP_GEBRUIKER` en een niet-leeg wachtwoordbestand; `WP_GEBRUIKER` leest hij bij de start (een wijziging vraagt een herstart van de container), het wachtwoordbestand elke ronde opnieuw. Een antwoord dat geen lijst is of meer dan 100 opdrachten bevat, logt hij met alleen het type, en dan volgt er geen ronde. Een opdracht met een ongeldige vorm logt hij met het `id` en de ronde stopt; de opdracht blijft open. Per stap:

| Antwoord van WordPress | Wat de container doet |
|------------------------|-----------------------|
| Stap 1, 200 met een lege lijst | Stap 2 |
| Stap 1, 200 met één evenement met id | `gelukt` met dat id |
| Stap 1, 200 met meer dan één evenement | `onzeker`, `site_onleesbaar` |
| Stap 1, 200 met precies één evenement waarvan de slug niet `planner-<kenmerk>` is (ook een lege slug of geen slug) | `onzeker`, `site_onleesbaar`. De container vraagt `_fields=id,slug` en controleert de slug zelf, want een filter dat niets doet zou het verkeerde concept koppelen |
| Stap 1, elk ander antwoord, ook 401, 403, 5xx en een time-out, een 200 dat geen JSON of geen lijst is, en één evenement zonder bruikbaar `id` (geen geheel getal van 1 tot 2^63-1) | Niets melden; de ronde stopt |
| Stap 2, 2xx met een id | `gelukt` |
| Stap 2, 2xx zonder bruikbaar id, of een antwoord boven 20 MB | `onzeker`, `site_onleesbaar` |
| Stap 2, 401 of 403 | `mislukt`, `site_geweigerd` |
| Stap 2, een andere 4xx dan 408 en 429, of een 3xx (niet gevolgd) | `mislukt`, `site_onleesbaar` |
| Stap 2, 408, 429, 5xx, time-out of verbroken verbinding, en het is de eerste of de tweede `POST` van de opdracht | Niets melden; de opdracht blijft open |
| Stap 2, dezelfde fouten bij de derde `POST` van de opdracht; of stap 1 vindt niets terwijl er al drie `POST`'s waren en de opdracht nog open staat | `onzeker`, `site_onleesbaar`; geen `POST` meer (besluit van de stakeholder, #206) |
| Het resultaat geeft geen 200 | Status loggen; de ronde stopt |

Na elk antwoord dat geen `gelukt` is, stopt de ronde (stap 4). Een antwoord op `GET /site/concepten` dat geen 200 is, logt de status en geeft geen ronde. Het niveau komt als kano-tekens met een spatie ertussen en één spatie vóór de titel (`🛶 🛶 Titel`), zoals dajaks.nl ze toont; het lezen accepteert beide vormen. Het wachtwoordbestand is één regel gewone ASCII-tekens: een bestand met twee regels of een ander teken slaat de ronde over met een melding. Een `WP_GEBRUIKER` met een dubbele punt of stuurteken stopt de container bij het starten. Het wachtwoord en de koppen met de inlog komen nooit in een log, in een melding of in `taakrun`.

Het lezen kent ook het `wp_id` van een opdracht: een gepubliceerd evenement met dat `wp_id` werkt de tijden van die les bij en maakt geen nieuwe activiteit; een activiteit wordt "op de site" als al haar opdrachten gepubliceerd zijn. Dat deel van het lezen hoort bij M4-06, net als `flask concepten proef` (**Proefconcept**) en het terugzetten op klaar (**Concept dat blijft liggen**).

**Lezen.** Elke minuut haalt de container het leesverzoek op. Een beheerder vraagt een lezing aan op de pagina **Klaar voor de site** (V7). Het verzoek is één rij in `leesverzoek`: `web` voegt hem toe, `GET /site/leesverzoek` verwijdert hem met `DELETE ... RETURNING`. De container leest bij een verzoek of na `LEES_INTERVAL`. Lezen gebeurt zonder inlog: alleen gepubliceerde evenementen, van 1 januari van het vorige jaar tot 18 maanden vooruit, plus de vier keuzelijsten. Een lege lijst meldt hij als `site_leeg` en stuurt hij niet door. Elke keuzelijst wordt vervangen door wat de site geeft. De API vergelijkt de activiteiten alleen binnen het venster `van` tot `tot`:

- bekend `wp_id`, van een activiteit of van een opdracht: bijwerken, want WordPress is leidend; een concept wordt "op de site", een cursus of training pas als alle vier lessen gepubliceerd zijn;
- alleen een categorie met de naam `clubtochten` (vergeleken in kleine letters): een wekelijkse tocht (ADR-016). De API bewaart hem met `wekelijks` aan; kalender, dashboard en waarschuwingen slaan hem over, `site_leeg` en de veiligheidsgrens tellen hem mee. Een geplande tocht heeft ook `toertochten`;
- onbekend `wp_id`: nieuwe activiteit met status "op de site", soort `overig` en een lege commissie, getoond als "van de site". Ze telt mee in de waarschuwingen (V5, ADR-016);
- ontbreekt een eerder gelezen activiteit: veld `van_site_weg_op` krijgt de datum, de activiteit blijft;
- minder dan de helft van de bekende activiteiten in het venster: niets verandert, 409, een run met reden `veiligheidsgrens` in `taakrun`.

Een bekende activiteit die op de site verschuift naar een begindatum buiten het venster, haalt de container niet op: hij vraagt alleen het venster en laat wat de site daarbuiten toch geeft weg (`tests/test_wordpress.py`, `test_een_evenement_buiten_het_venster_gaat_niet_mee_ook_als_de_site_het_geeft`). De API mist haar dus en zet `van_site_weg_op` (`tests/test_site.py`, `test_een_ontbrekende_activiteit_krijgt_van_site_weg_op_en_blijft_bestaan`); de oude datum blijft tot een beheerder hem aanpast of het venster de nieuwe datum bevat. Besluit van de stakeholder, 2026-12-31, #181.

**Redenen van een mislukte lezing.** De container leest alles eerst en geeft pas daarna door. Mislukt één antwoord, dan stuurt hij niets naar `PUT /site/activiteiten` en meldt hij de reden via `POST /bronnen/wordpress/lezen-mislukt`:

| Antwoord van de site | Reden |
|----------------------|-------|
| Geen antwoord: verbinding geweigerd of verbroken, time-out van 20 seconden | `site_onbereikbaar` |
| 5xx | `site_onbereikbaar` |
| 401 of 403 | `site_geweigerd` |
| Elke andere status dan 200, zoals 3xx (omleiding), 404 en 429 | `site_onleesbaar` |
| Antwoord groter dan 20 MB, of alle antwoorden van één lezing samen groter dan 32 MiB | `site_onleesbaar` |
| Geen JSON, `total_pages` geen geheel getal, of de lijst ontbreekt | `site_onleesbaar` |
| Meer activiteiten dan het maximum, meer dan 1000 keuzes in een lijst, of meer pagina's dan `MAX_PAGINAS` | `site_onleesbaar` |
| Een keuze zonder geldig id of naam | `site_onleesbaar` |
| Een fout die de container niet voorzag | `site_onleesbaar` |
| Geen evenement in het venster | `site_leeg` |

`MAX_PAGINAS` is het maximum aantal activiteiten gedeeld door 50 (het maximum per pagina van The Events Calendar), plus 2.

**Niveau.** Het niveau is in de planner een getal van 0 tot 3 en op de site het aantal kano-tekens vooraan in de titel; 0 is geen teken (V2, ADR-016).

**Keuzes en organisator.** Een activiteit en een vaste activiteit bewaren categorieën en tags als lijsten van `wp_id`, en locatie en organisator elk als één `wp_id` (V4). De vaste activiteit geeft haar keuzes mee aan elk nieuw idee; de bewerker wijzigt ze per activiteit tot klaar (V3, ADR-016). De naam van een organisator staat alleen in de keuzelijst, die van de openbare site komt. De opschoning maakt de organisator van een activiteit 5 jaar na de einddatum leeg (ADR-006).

**Grens van de lezing.** De body blijft onder 2 MiB (V10). Het maximum is 2000 activiteiten per aanroep (`MAX_ACTIVITEITEN`, gelijk in API en container, met een test die ze vergelijkt). De container schrijft de body als UTF-8 (`json.dumps` met `ensure_ascii=False`). Hij meet de body vóór het versturen: boven 2 MiB meldt hij `site_onleesbaar` en stuurt hij niets. De 413 van de API blijft het vangnet. Besluit van foundation, 2026-12-30 (#180).

De reden staat in de meting van M4-02 (#180): met een titel van 100, een beschrijving van 2000 en een link van 500 tekens passen er 726 activiteiten met gewone letters onder 2 MiB, maar 131 als `json.dumps` alles als `\uXXXX` schrijft. Het venster van ongeveer 30 maanden bevat zo'n 130 wekelijkse tochten en een paar honderd activiteiten per jaar, samen 900 tot 1100. Een grens van 131 laat elke lezing mislukken. Met UTF-8 kost een letter met accent 2 bytes in plaats van 6, en een emoji 4 in plaats van 12; bij de langste teksten passen er dan 726 met gewone letters en 382 als elk teken 2 bytes is. Echte beschrijvingen zijn veel korter dan 2000 tekens, zodat 2000 activiteiten de verwachte omvang met een marge van ongeveer twee keer dekt. Een venster dat toch boven 2 MiB komt, mislukt zichtbaar als `site_onleesbaar` in `taakrun` en niet als een 413 die alleen in het log van de container staat.

**Geheugen van de lezing.** De container houdt de pagina's van de evenementen vast tot het einde van de lezing, want hij zet ze pas daarna om. Daarom telt hij de bytes van alle antwoorden van één lezing samen (evenementen en de vier keuzelijsten): boven `MAX_LEZING` (vaste constante, 32 MiB, geen instelling) meldt hij `site_onleesbaar` en stuurt hij niets. Hij telt vóór het omzetten van een pagina, zodat de pagina die over de grens gaat niet meer wordt omgezet. De grens van 20 MB per antwoord blijft gelden. De onderbouwing is de meting in `documentatie/beheer/integratiecontainers.md`: een antwoord van 20 MB met kleine JSON-objecten gaf een piek van 580 MB, ongeveer 28 keer de bytes. Met 32 MiB vastgehouden pagina's is de rekenkundige slechtste piek ongeveer 950 MB (28 keer 32 MiB, plus de pagina die wordt omgezet), onder `mem_limit` (1200m). Aegis mat op 2027-01-02 de slechtste vorm (geneste lijsten, 20 plus 12 MiB) in een container met `-m 1200m`: piek 867 MiB, zonder OOM. Een echte lezing is veel kleiner: 900 tot 1100 evenementen van enkele kilobytes zijn enkele MB (geschat, niet gemeten). Besluit van bedrock, binnen het voorstel van #190 (AEG-04 uit de review van #180).

**Concepten.** Een beheerder kiest op de pagina **Klaar voor de site** activiteiten met status klaar. Per activiteit ontstaat één opdracht, bij een cursus of training één per les, elk met een kenmerk van 16 hexadecimale tekens uit `secrets`; de status wordt concept (ADR-016). Een tweede opdracht voor dezelfde activiteit of les bestaat niet. Elke opdracht bewaart start en eind van haar les en het `wp_id` uit het resultaat; zo herkent het lezen de vier lessen als één cursus, en het werkt daar de tijden van de les bij. Voor elke open opdracht doet de container:

1. Zoeken naar een concept met slug `planner-<kenmerk>` van het eigen account, met `GET /wp-json/wp/v2/tribe_events?slug=planner-<kenmerk>&status=any&context=edit`. Gevonden: `gelukt` met dat `wp_id`. Het slugfilter van The Events Calendar (`/tribe/events/v1/events?slug=`) negeert de parameter; daarom het kernendpoint van WordPress (P3).
2. Anders `POST` naar `/wp-json/tribe/events/v1/events` met `status: draft`, de slug, titel en omschrijving HTML-gecodeerd, ook `[` (als `&#91;`, zodat WordPress een shortcode niet uitvoert; het lezen decodeert met `html.unescape` en geeft dezelfde tekst terug, #207), het niveau als kano-tekens en de keuzes als gehele getallen (`wp_id`). Een keuze als tekst maakt in The Events Calendar een nieuwe tag aan (M4-01).
3. Antwoord met id: `gelukt`. Een 4xx: `mislukt`, er is niets gemaakt; 408 en 429 zijn tijdelijk en gelden als een 5xx. Een time-out, verbroken verbinding, 408, 429 of 5xx: niets melden; de opdracht blijft open en de volgende ronde begint weer bij stap 1. De container stuurt per opdracht hooguit 3 `POST`'s, wat de site ook antwoordt: de teller loopt vlak vóór elke `POST`. Is de grens bereikt en vindt stap 1 het concept niet, dan meldt hij `onzeker` met `site_onleesbaar` en stuurt hij geen `POST` meer, zodat er hooguit drie concepten ontstaan en de wachtrij vrijkomt (besluit van de stakeholder, 2026-12-31, #206; F3 geldt voor de eerste twee `POST`'s). Een ronde waarin stap 1 faalt stuurt geen `POST`, telt niet mee en meldt niets, ook niet op de grens. De teller gaat weg als de planner het resultaat met 200 aannam (een heropende opdracht begint dan bij nul) en als de opdracht niet meer in de lijst van `GET /site/concepten` staat. Neemt de planner de melding niet aan, dan blijft de teller staan en volgt geen vierde `POST`. De teller staat in het geheugen van de container en begint na een herstart opnieuw.
4. Na de eerste fout stopt de ronde.

Het account Medewerker kan niet publiceren. Vraagt het toch `publish`, dan weigert WordPress niet maar geeft het 201 met status `pending` (P1). De container vraagt altijd `draft` en rekent een antwoord met id als `gelukt`, welke status er ook in staat. Bij `pending` laat WordPress de slug leeg, zodat stap 1 zo'n concept niet vindt; met `draft` speelt dat niet (P2). WordPress maakt de slug van een concept niet uniek; stap 1 en één opdracht per kenmerk voorkomen een tweede concept.

Een mislukte of onzekere opdracht zet een beheerder op **Klaar voor de site** opnieuw open, met hetzelfde kenmerk (V7). Opnieuw openen na een wijziging van de activiteit levert het oude concept op als dat al bestond; WordPress is dan leidend.

**Proefconcept.** Het ene proefconcept van M4-12 ontstaat met `flask concepten proef <activiteit-id>` in `web`, terwijl de knop uit staat (V6). De opdracht maakt één opdracht voor één activiteit met status klaar die geen cursus of training is, en schrijft een logregel `concept.proef` (ADR-006). Bestaat er al een opdracht voor die activiteit, dan weigert ze.

**Concept dat blijft liggen.** Staat een activiteit 30 dagen op concept, dan waarschuwt de statuspagina (ADR-010); de termijn loopt vanaf `activiteit.concept_sinds`, dat bij klaarzetten en bij opnieuw klaarzetten wordt gezet en bij terugzetten op klaar leeg wordt (M4-08). Een beheerder kijkt in WordPress en zet haar op de pagina van de activiteit met de hand terug op klaar (V7). Stuurt hij haar later opnieuw, dan gaat dezelfde opdracht weer open met hetzelfde kenmerk; bestaat het oude concept nog, dan vindt stap 1 het en ontstaat er geen tweede. Bij een cursus gaan alleen de opdrachten open waarvan het lezen de les nog niet gepubliceerd vond. Staat er al een les op de site, dan blijft de begindatum vast. Terugzetten op klaar kan niet zolang de activiteit een open opdracht heeft, en opnieuw openen alleen als de activiteit op concept staat. Een activiteit met een opdracht gaat niet meer terug naar idee (M4-06).

**Grenzen.** De container volgt geen omleidingen, heeft een time-out van 20 seconden, leest hooguit 20 MB per antwoord en draait zonder root en alleen-lezen. Zonder `WP_GEBRUIKER` of zonder wachtwoord slaat hij de concepten over en leest hij alleen. De knop staat alleen aan met `CONCEPTEN_INGESCHAKELD=aan` (ADR-009). De integratiecontainer krijgt één robottoken met beide rechten (ADR-005), uit `secrets/api_token`; hij leest het bestand elke ronde opnieuw.

**Testopstelling.** `testopstelling/wordpress/` bevat een compose met WordPress, MariaDB en The Events Calendar op een vaste versie, alleen op 127.0.0.1, met nepgegevens.

## Proeven

| # | Proef op de lokale WordPress | Als hij faalt |
|---|------------------------------|---------------|
| P1 | Medewerker maakt via de API een concept met categorie, tag, locatie en organisator, en kan niet publiceren (`publish` geeft `pending`) | Nieuw besluit van de stakeholder over Auteur |
| P2 | De slug `planner-<kenmerk>` blijft op het concept staan | Zoeken op kenmerk in een ander veld, nieuw voorstel |
| P3 | Het account vindt zijn eigen concept op slug | Na een onbekende uitkomst meldt de container `onzeker` en kijkt een beheerder in WordPress |
| P4 | Na publiceren door een redacteur vindt het lezen het evenement met hetzelfde `wp_id` | Koppelen op slug |

M4-01 (#159) draaide de vier proeven op 2026-12-30 op WordPress 6.9.4 en The Events Calendar 6.18.7.1: alle vier geslaagd, P3 via het kernendpoint van WordPress. Het gedrag op dajaks.nl is nog niet getoetst; dat gebeurt bij het proefconcept. Dat toetst ook stap 1: na het proefconcept volgt één eenmalige container, alleen `GET`, die zoekt op het kenmerk van de proef. Verwacht: `gelukt` met hetzelfde `wp_id` en geen tweede concept in WordPress (#206). Zonder die toets weet niemand of stap 1 op dajaks.nl een bestaand concept vindt, en dan steunt "geen dubbel concept" op een aanname.

Faalt een proef, dan wijzigt alleen het deel Concepten (V1). Daarna volgt alleen lezen op dajaks.nl, dan één proefconcept dat na de proef met de hand wordt verwijderd, en pas dan `CONCEPTEN_INGESCHAKELD=aan`. Alles zit in één release: die gaat live met `WP_GEBRUIKER` leeg en de knop uit, en proefconcept en knop volgen via de configuratie (V9). Vóór het proefconcept maakt de stakeholder via het sitebeheer een back-up en het account Medewerker, en na de proef verwijdert hij het proefconcept (V8).

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Concepten bijwerken | Velden kunnen terugspringen; WordPress is leidend |
| Plugin in WordPress | Extra code op de site; de stakeholder wil geen plugin |
| Lezen met het account | Meer rechten dan nodig; gepubliceerde evenementen zijn openbaar |
| Bij een onbekende uitkomst direct opnieuw maken | Kans op een dubbel concept |
| Een eigen route `/site/lezen-mislukt` | De route `/bronnen/{bron}/lezen-mislukt` van ADR-017 doet hetzelfde; `wordpress` komt erbij met het recht `site:importeren` |
| De knop tijdelijk aanzetten voor het proefconcept | Kan meer opdrachten opleveren dan één (V6) |

## Gevolgen

- Een concept dat een redacteur weggooit, blijft in de planner op concept staan tot een beheerder het terugzet.
- Een activiteit met status concept of op de site is in de planner alleen te lezen.
- De rol `planner_web` maakt opdrachten en wijzigt van een opdracht alleen uitkomst en reden (opnieuw openen); `wp_id` en kenmerk wijzigt ze niet. De rol `planner_api` leest en schrijft activiteiten, keuzelijsten en opdrachten (maar maakt geen opdracht en wijzigt geen kenmerk), leest en verwijdert `leesverzoek`, voegt rijen toe aan `taakrun` en `logregel`, en werkt van een token alleen `laatst_gebruikt_op` bij. Op accounts heeft ze niets.
- Na een verbroken verbinding vindt stap 1 het concept terug (P3, lokaal). Andere plugins of rollen op dajaks.nl kunnen dat anders maken; het proefconcept toetst het (stap 1 apart, #206).
- Vindt stap 1 een bestaand concept niet, dan stuurt de container hooguit drie `POST`'s per opdracht voordat hij `onzeker` meldt, wat de site ook antwoordt. Na een herstart van de container begint de teller opnieuw, dus er kunnen er dan meer zijn; een beheerder kijkt bij `onzeker` in WordPress.
- Een lezing met meer dan 2000 activiteiten in het venster of een body boven 2 MiB mislukt met `site_onleesbaar`. Groeit de vereniging zo ver, dan is een kleiner venster of lezen in delen nodig.
- Een cursus kan deels op de site staan en blijft dan concept. Het dashboard toont per cursus hoeveel lessen een `wp_id` hebben.
- Krijgt een geplande tocht op de site alleen `clubtochten`, dan verdwijnt hij uit kalender en dashboard.
- `site_leeg` is nooit terecht: het venster bevat altijd de wekelijkse tochten.
- Een organisator die van de site verdwijnt, staat niet meer in de keuzelijst; een activiteit houdt haar `wp_id` tot de opschoning.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Concept na 30 dagen: waarschuwing en terugzetten met de hand (besluit 2026-12-23), open vraag 1 vervalt; `BRON` voor hetzelfde image in ADR-017 |
| v1.2.0 | 2026-12-23 | Opdracht per les bij cursus en training, met `wp_id` en tijden per opdracht; wekelijkse tochten met alleen `clubtochten` (besluiten 2026-12-23), open vraag 2 beantwoord; open vragen 3 en 4 |
| v1.3.0 | 2026-12-23 | Categorie `clubtochten` bevestigd en toevoeging "les 2 van 4" in de titel (besluiten 2026-12-23); open vragen 3 en 4 vervallen |
| v1.4.0 | 2026-12-28 | Deels vastgesteld: image, grenzen en testopstelling voor ADR-017 (milestone 3, V3) |
| v1.5.0 | 2026-12-30 | Besluiten V1 tot en met V10 (milestone 4): containers, aanroepen en lezen vastgesteld, concepten voorstel tot na M4-01; contract per aanroep uitgewerkt; keuzes in `PUT` als `wp_id` in plaats van namen; storing melden via `/bronnen/wordpress/lezen-mislukt`; "les 2 van 4" komt van de API; leesverzoek als rij in `leesverzoek`; niveau 0 tot 3, keuzes en organisator als `wp_id`, activiteit alleen op de site, proefconcept via de CLI, plaats van leesverzoek en terugzetten, één release, grens 2 MiB met het aantal activiteiten als open meetpunt (5000 vervalt) |
| v1.6.0 | 2026-12-30 | Concepten en Concept dat blijft liggen vastgesteld (besluit stakeholder 2026-12-30, #164, #165): stap 1 zoekt via `/wp/v2/tribe_events?slug=…&status=any&context=edit` (P3); `publish` door een Medewerker geeft `pending` in plaats van een weigering (P1); keuzes als gehele getallen; uitkomst M4-01 bij de proeven |
| v1.6.0 | 2026-12-30 | `link` mag `null` zijn in `PUT /site/activiteiten` (zoals gebouwd in M4-02) |
| v1.6.0 | 2026-12-30 | Hooguit 1000 keuzes per keuzelijst, gelijk in API en container (`MAX_KEUZES`) |
| v1.6.0 | 2026-12-30 | Jaar 2000 tot en met 2100 voor `start` en `eind` van een activiteit, zoals gebouwd; niet voor `van` en `tot` |
| v1.6.0 | 2026-12-30 | Een begindatum buiten het venster telt als ongeldig (herstel AEG-01, M4-02); een bekende activiteit die buiten het venster verschuift is open (#181) |
| v1.6.0 | 2026-12-30 | Tabel met redenen van een mislukte lezing per antwoord van de site (zoals gebouwd in M4-03) |
| v1.6.0 | 2026-12-30 | Grens van de lezing: 2000 activiteiten, body als UTF-8, de container meldt een body boven 2 MiB als `site_onleesbaar`, 413 als vangnet (besluit foundation, #180); open meetpunt vervalt |
| v1.6.1 | 2026-12-30 | Hooguit 1000 `wp_id` in `categorieen` en `tags` per activiteit, gelijk aan `MAX_KEUZES` (advies aegis M4-04, gebouwd met #180) |
| v1.6.2 | 2026-12-31 | Contract van de concepten uitgewerkt voor de bouw in twee lijnen (M4-06, M4-07): velden en grenzen van `GET /site/concepten`, het resultaat, wat de container per antwoord van WordPress doet; het lezen kent het `wp_id` van een opdracht (regie, binnen de besluiten van 2026-12-30) |
| v1.6.3 | 2026-12-31 | Contract van de concepten aangevuld uit de bouw van M4-07: controle op de slug bij stap 1, de antwoorden die onder "elk ander antwoord" vallen, de vorm van de kano-tekens, de eisen aan het wachtwoordbestand en `WP_GEBRUIKER` (besluit regie, F1 tot en met F7); `WP_GEBRUIKER` wordt bij de start gelezen, het wachtwoordbestand elke ronde; een titel met een niet-afdrukbaar teken of een beschrijving met een stuurteken (behalve `\n`) is een ongeldige vorm |
| v1.6.4 | 2026-12-31 | Uit de bouw van M4-06 (#164): een dubbel `wp_id` sluit de opdracht als `onzeker` in plaats van 422, met het slot van de lezing (AEG-01); `id` boven 2^31-1 geeft 404; terugzetten en opnieuw openen begrensd; geen terug naar idee met een opdracht; rechten van `planner_web` op opdrachten (regie, binnen de besluiten van 2026-12-30) |
| v1.6.5 | 2026-12-31 | Besluit F3 van de stakeholder (#165): een 408 of 429 bij het maken van een concept is tijdelijk; de container meldt niets en de volgende ronde zoekt eerst op slug |
| v1.6.6 | 2026-12-31 | Uit de bouw van M4-08 (#166, migratie 0021): `opdracht.geopend_op` en `activiteit.concept_sinds` voor de waarschuwingen van de statuspagina (ADR-010) |
| v1.6.7 | 2026-12-31 | Besluit van de stakeholder (#206): een grens van 3 pogingen per opdracht (`onzeker`, `site_onleesbaar`); het proefconcept toetst stap 1 op dajaks.nl; `[` wordt `&#91;` in titel en omschrijving (#207) |
| v1.6.8 | 2026-12-31 | Besluit van de stakeholder (#181): een bekende activiteit die buiten het venster verschuift, telt als verdwenen (het bestaande gedrag; de vorige tekst zei ten onrechte ongeldig); een falende stap 1 meldt ook op de grens niets (SEN-08) |
| v1.6.9 | 2027-01-02 | Grens van 32 MiB op alle antwoorden van één lezing samen (`MAX_LEZING`), zodat de container niet door `mem_limit` gaat (#190, AEG-04) |
