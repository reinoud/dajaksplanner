# ADR-012 Integratiecontainer WordPress

**Status:** Vastgesteld op 2026-12-28 (milestone 3, V3): het eigen image zonder applicatiecode, de **Grenzen** en de **Testopstelling**. Vastgesteld op 2026-12-30 (milestone 4, V1): **Containers en netwerken**, **Aanroepen naar de planner** en **Lezen**. Voorstel tot na de proeven van M4-01: **Concepten** en **Concept dat blijft liggen**
**Datum:** 2026-12-23
**Versie:** v1.5.0
**Bron:** afgeleid van botenloodsbeheer ADR-012 v1.14.0; besluiten van de stakeholder van 2026-12-23 en 2026-12-30 (`werk/backlog/milestone-4-wordpress.md` §7, V1 tot en met V10); lessen uit het prototype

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
| `activiteiten` | Lijst van 0 tot het maximum (zie **Grens van de lezing**) |
| activiteit | `wp_id` (geheel getal vanaf 1, uniek in de aanroep), `titel` (platte tekst, 1 tot 100 tekens), `niveau` (0 tot 3), `start` en `eind` (`JJJJ-MM-DDTHH:MM`, lokale tijd Europe/Amsterdam, eind niet vóór start), `hele_dag` (boolean), `beschrijving` (platte tekst, hooguit 2000 tekens), `locatie` en `organisator` (`wp_id` of `null`), `categorieen` en `tags` (lijsten van `wp_id`), `link` (begint met `https://`, hooguit 500 tekens) |
| `keuzelijsten` | `{"categorieen", "tags", "locaties", "organisatoren"}`, elk `[{"wp_id", "naam"}]`, naam platte tekst van 1 tot 100 tekens |

De container decodeert HTML, haalt de kano-tekens uit de titel en kort titel en beschrijving in tot de grens. Een activiteit met een ongeldige vorm telt als ongeldig en de rest gaat door; heeft ze een geldig `wp_id`, dan telt ze niet als verdwenen. Een ongeldige vorm van het geheel of van een keuzelijst geeft 422.

`GET /site/concepten` levert de keuzes als `wp_id`. Een `wp_id` die niet meer in de keuzelijst staat, laat de API weg. Bij een les van een cursus of training staat "les 2 van 4" al in de titel; de container zet alleen de kano-tekens ervoor.

**Lezen.** Elke minuut haalt de container het leesverzoek op. Een beheerder vraagt een lezing aan op de pagina **Klaar voor de site** (V7). Het verzoek is één rij in `leesverzoek`: `web` voegt hem toe, `GET /site/leesverzoek` verwijdert hem met `DELETE ... RETURNING`. De container leest bij een verzoek of na `LEES_INTERVAL`. Lezen gebeurt zonder inlog: alleen gepubliceerde evenementen, van 1 januari van het vorige jaar tot 18 maanden vooruit, plus de vier keuzelijsten. Een lege lijst meldt hij als `site_leeg` en stuurt hij niet door. Elke keuzelijst wordt vervangen door wat de site geeft. De API vergelijkt de activiteiten alleen binnen het venster `van` tot `tot`:

- bekend `wp_id`, van een activiteit of van een opdracht: bijwerken, want WordPress is leidend; een concept wordt "op de site", een cursus of training pas als alle vier lessen gepubliceerd zijn;
- alleen een categorie met de naam `clubtochten` (vergeleken in kleine letters): een wekelijkse tocht (ADR-016). De API bewaart hem met `wekelijks` aan; kalender, dashboard en waarschuwingen slaan hem over, `site_leeg` en de veiligheidsgrens tellen hem mee. Een geplande tocht heeft ook `toertochten`;
- onbekend `wp_id`: nieuwe activiteit met status "op de site", soort `overig` en een lege commissie, getoond als "van de site". Ze telt mee in de waarschuwingen (V5, ADR-016);
- ontbreekt een eerder gelezen activiteit: veld `van_site_weg_op` krijgt de datum, de activiteit blijft;
- minder dan de helft van de bekende activiteiten in het venster: niets verandert, 409, een run met reden `veiligheidsgrens` in `taakrun`.

**Niveau.** Het niveau is in de planner een getal van 0 tot 3 en op de site het aantal kano-tekens vooraan in de titel; 0 is geen teken (V2, ADR-016).

**Keuzes en organisator.** Een activiteit en een vaste activiteit bewaren categorieën en tags als lijsten van `wp_id`, en locatie en organisator elk als één `wp_id` (V4). De vaste activiteit geeft haar keuzes mee aan elk nieuw idee; de bewerker wijzigt ze per activiteit tot klaar (V3, ADR-016). De naam van een organisator staat alleen in de keuzelijst, die van de openbare site komt. De opschoning maakt de organisator van een activiteit 5 jaar na de einddatum leeg (ADR-006).

**Grens van de lezing.** De body blijft onder 2 MiB (V10). Het maximum aantal activiteiten per aanroep is een open meetpunt: M4-02 meet met de testopstelling hoeveel activiteiten met een beschrijving van 2000 tekens binnen die grens passen, en foundation legt het getal daarna hier vast. Tot die meting is er geen vastgesteld aantal.

**Concepten** (voorstel tot na M4-01). Een beheerder kiest op de pagina **Klaar voor de site** activiteiten met status klaar. Per activiteit ontstaat één opdracht, bij een cursus of training één per les, elk met een kenmerk van 16 hexadecimale tekens uit `secrets`; de status wordt concept (ADR-016). Een tweede opdracht voor dezelfde activiteit of les bestaat niet. Elke opdracht bewaart start en eind van haar les en het `wp_id` uit het resultaat; zo herkent het lezen de vier lessen als één cursus, en het werkt daar de tijden van de les bij. Voor elke open opdracht doet de container:

1. Zoeken naar een concept met slug `planner-<kenmerk>` van het eigen account. Gevonden: `gelukt` met dat `wp_id`.
2. Anders `POST` naar `/wp-json/tribe/events/v1/events` met `status: draft`, de slug, titel en omschrijving HTML-gecodeerd en het niveau als kano-tekens.
3. Antwoord met id: `gelukt`. Een 4xx: `mislukt`, er is niets gemaakt. Een time-out, verbroken verbinding of 5xx: niets melden; de opdracht blijft open en de volgende ronde begint weer bij stap 1.
4. Na de eerste fout stopt de ronde.

Een mislukte of onzekere opdracht zet een beheerder op **Klaar voor de site** opnieuw open, met hetzelfde kenmerk (V7). Opnieuw openen na een wijziging van de activiteit levert het oude concept op als dat al bestond; WordPress is dan leidend.

**Proefconcept.** Het ene proefconcept van M4-12 ontstaat met `flask concepten proef <activiteit-id>` in `web`, terwijl de knop uit staat (V6). De opdracht maakt één opdracht voor één activiteit met status klaar die geen cursus of training is, en schrijft een logregel `concept.proef` (ADR-006). Bestaat er al een opdracht voor die activiteit, dan weigert ze.

**Concept dat blijft liggen** (voorstel tot na M4-01). Staat een activiteit 30 dagen op concept, dan waarschuwt de statuspagina (ADR-010). Een beheerder kijkt in WordPress en zet haar op de pagina van de activiteit met de hand terug op klaar (V7). Stuurt hij haar later opnieuw, dan gaat dezelfde opdracht weer open met hetzelfde kenmerk; bestaat het oude concept nog, dan vindt stap 1 het en ontstaat er geen tweede. Bij een cursus gaan alleen de opdrachten open waarvan het lezen de les nog niet gepubliceerd vond. Staat er al een les op de site, dan blijft de begindatum vast.

**Grenzen.** De container volgt geen omleidingen, heeft een time-out van 20 seconden, leest hooguit 20 MB per antwoord en draait zonder root en alleen-lezen. Zonder `WP_GEBRUIKER` of zonder wachtwoord slaat hij de concepten over en leest hij alleen. De knop staat alleen aan met `CONCEPTEN_INGESCHAKELD=aan` (ADR-009). De integratiecontainer krijgt één robottoken met beide rechten (ADR-005), uit `secrets/api_token`; hij leest het bestand elke ronde opnieuw.

**Testopstelling.** `testopstelling/wordpress/` bevat een compose met WordPress, MariaDB en The Events Calendar op een vaste versie, alleen op 127.0.0.1, met nepgegevens.

## Proeven

| # | Proef op de lokale WordPress | Als hij faalt |
|---|------------------------------|---------------|
| P1 | Medewerker maakt via de API een concept met categorie, tag, locatie en organisator, en kan niet publiceren | Nieuw besluit van de stakeholder over Auteur |
| P2 | De slug `planner-<kenmerk>` blijft op het concept staan | Zoeken op kenmerk in een ander veld, nieuw voorstel |
| P3 | Het account vindt zijn eigen concept op slug | Na een onbekende uitkomst meldt de container `onzeker` en kijkt een beheerder in WordPress |
| P4 | Na publiceren door een redacteur vindt het lezen het evenement met hetzelfde `wp_id` | Koppelen op slug |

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
- De rol `planner_api` leest en schrijft activiteiten, keuzelijsten en opdrachten, leest en verwijdert `leesverzoek`, voegt rijen toe aan `taakrun` en `logregel`, en werkt van een token alleen `laatst_gebruikt_op` bij. Op accounts heeft ze niets.
- Lukt P3 niet, dan kost elke verbroken verbinding een handmatige controle.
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
