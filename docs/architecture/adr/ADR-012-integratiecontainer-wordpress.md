# ADR-012 Integratiecontainer WordPress

**Status:** Voorstel, 2026-12-23. Deels vastgesteld op 2026-12-28 (milestone 3, V3): het eigen image zonder applicatiecode, de **Grenzen** en de **Testopstelling**, voor zover ADR-017 ze overneemt. De rest wordt vastgesteld bij de start van milestone 4
**Datum:** 2026-12-23
**Versie:** v1.4.0
**Bron:** afgeleid van botenloodsbeheer ADR-012 v1.14.0; besluiten van de stakeholder van 2026-12-23; lessen uit het prototype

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

**Aanroepen naar de planner.** Het contract staat in `app/api/openapi.yaml`; een test vergelijkt het met de routes.

| Aanroep | Recht | Argumenten | Terugkeerwaarde |
|---------|-------|------------|-----------------|
| `GET /api/v1/ik` | elk geldig token | geen | 200 `{"token", "rechten", "verloopt_op"}` |
| `GET /api/v1/site/leesverzoek` | `site:importeren` | geen | 200 `{"aangevraagd": true}` of `false` |
| `PUT /api/v1/site/activiteiten` | `site:importeren` | `{"van", "tot", "activiteiten": [...], "keuzelijsten": {"categorieen", "tags", "locaties", "organisatoren"}}`; activiteit: `wp_id`, `titel`, `niveau` (0 tot 3), `start`, `eind`, `hele_dag`, `beschrijving` (platte tekst), `locatie`, `organisator`, `categorieen`, `tags` (namen), `link`; keuzelijst: `[{"wp_id", "naam"}]` | 200 `{"ontvangen", "nieuw", "bijgewerkt", "gepubliceerd", "verdwenen", "ongeldig"}`; 409 bij de veiligheidsgrens of een lopende lezing; 413 boven 2 MB; 422 bij een ongeldige vorm of meer dan 5000 activiteiten |
| `POST /api/v1/site/lezen-mislukt` | `site:importeren` | `{"reden"}`: `site_onbereikbaar`, `site_geweigerd`, `site_onleesbaar` of `site_leeg` | 201; andere reden 422 |
| `GET /api/v1/site/concepten` | `concepten:verwerken` | geen | 200 `[{"id", "kenmerk", "titel", "niveau", "beschrijving", "start", "eind", "hele_dag", "categorieen", "tags", "locatie", "organisator"}]`, alleen open opdrachten; keuzes als `wp_id` |
| `POST /api/v1/site/concepten/<id>/resultaat` | `concepten:verwerken` | `{"uitkomst": "gelukt", "wp_id"}` of `{"uitkomst": "mislukt" of "onzeker", "reden"}`, reden: `site_onbereikbaar`, `site_geweigerd`, `site_onleesbaar` | 200; 404 als de opdracht niet bestaat of niet open is; 422 bij een andere vorm |

**Lezen.** Elke minuut vraagt de container het leesverzoek op. Hij leest bij een verzoek van een beheerder of na `LEES_INTERVAL`. Lezen gebeurt zonder inlog: alleen gepubliceerde evenementen, van 1 januari van het vorige jaar tot 18 maanden vooruit, plus de vier keuzelijsten. Een lege lijst meldt hij als `site_leeg` en stuurt hij niet door. De API vergelijkt alleen binnen het venster `van` tot `tot`:

- bekend `wp_id`, van een activiteit of van een opdracht: bijwerken, want WordPress is leidend; een concept wordt "op de site", een cursus of training pas als alle vier lessen gepubliceerd zijn;
- alleen de categorie `clubtochten`: een wekelijkse tocht (ADR-016). De API vergelijkt de naam in kleine letters en bewaart hem met `wekelijks` aan; kalender, dashboard en waarschuwingen slaan hem over, `site_leeg` en de veiligheidsgrens tellen hem mee. Een geplande tocht heeft ook `toertochten`;
- onbekend `wp_id`: nieuwe activiteit met status "op de site";
- ontbreekt een eerder gelezen activiteit: veld `van_site_weg_op` krijgt de datum, de activiteit blijft;
- minder dan de helft van de bekende activiteiten in het venster: niets verandert, 409, een run met reden `veiligheidsgrens` in `taakrun`.

**Concepten.** Een beheerder kiest op de pagina **Klaar voor de site** activiteiten met status klaar. Per activiteit ontstaat één opdracht, bij een cursus of training één per les, elk met een kenmerk van 16 hexadecimale tekens uit `secrets`; de status wordt concept (ADR-016). Een tweede opdracht voor dezelfde activiteit of les bestaat niet. Elke opdracht bewaart start en eind van haar les en het `wp_id` uit het resultaat; zo herkent het lezen de vier lessen als één cursus, en het werkt daar de tijden van de les bij. Voor elke open opdracht doet de container:

1. Zoeken naar een concept met slug `planner-<kenmerk>` van het eigen account. Gevonden: `gelukt` met dat `wp_id`.
2. Anders `POST` naar `/wp-json/tribe/events/v1/events` met `status: draft`, de slug, titel en omschrijving HTML-gecodeerd en het niveau als kano-tekens. Bij een les van een cursus of training krijgt de titel de toevoeging "les 2 van 4".
3. Antwoord met id: `gelukt`. Een 4xx: `mislukt`, er is niets gemaakt. Een time-out, verbroken verbinding of 5xx: niets melden; de opdracht blijft open en de volgende ronde begint weer bij stap 1.
4. Na de eerste fout stopt de ronde.

Een mislukte of onzekere opdracht zet een beheerder opnieuw open, met hetzelfde kenmerk. Opnieuw openen na een wijziging van de activiteit levert het oude concept op als dat al bestond; WordPress is dan leidend.

**Concept dat blijft liggen.** Staat een activiteit 30 dagen op concept, dan waarschuwt de statuspagina (ADR-010). Een beheerder kijkt in WordPress en zet haar met de hand terug op klaar. Stuurt hij haar later opnieuw, dan gaat dezelfde opdracht weer open met hetzelfde kenmerk; bestaat het oude concept nog, dan vindt stap 1 het en ontstaat er geen tweede. Bij een cursus gaan alleen de opdrachten open waarvan het lezen de les nog niet gepubliceerd vond. Staat er al een les op de site, dan blijft de begindatum vast.

**Grenzen.** De container volgt geen omleidingen, heeft een time-out van 20 seconden, leest hooguit 20 MB per antwoord en draait zonder root en alleen-lezen. Zonder `WP_GEBRUIKER` of zonder wachtwoord slaat hij de concepten over en leest hij alleen. De knop staat alleen aan met `CONCEPTEN_INGESCHAKELD=aan` (ADR-009). De integratiecontainer krijgt één robottoken met beide rechten (ADR-005), uit `secrets/api_token`; hij leest het bestand elke ronde opnieuw.

**Testopstelling.** `testopstelling/wordpress/` bevat een compose met WordPress, MariaDB en The Events Calendar op een vaste versie, alleen op 127.0.0.1, met nepgegevens.

## Proeven

| # | Proef op de lokale WordPress | Als hij faalt |
|---|------------------------------|---------------|
| P1 | Medewerker maakt via de API een concept met categorie, tag, locatie en organisator, en kan niet publiceren | Nieuw besluit van de stakeholder over Auteur |
| P2 | De slug `planner-<kenmerk>` blijft op het concept staan | Zoeken op kenmerk in een ander veld, nieuw voorstel |
| P3 | Het account vindt zijn eigen concept op slug | Na een onbekende uitkomst meldt de container `onzeker` en kijkt een beheerder in WordPress |
| P4 | Na publiceren door een redacteur vindt het lezen het evenement met hetzelfde `wp_id` | Koppelen op slug |

Daarna volgt alleen lezen op dajaks.nl, dan één proefconcept dat na de proef met de hand wordt verwijderd, en pas dan `CONCEPTEN_INGESCHAKELD=aan`. De site maakt vóór het proefconcept een back-up.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Concepten bijwerken | Velden kunnen terugspringen; WordPress is leidend |
| Plugin in WordPress | Extra code op de site; de stakeholder wil geen plugin |
| Lezen met het account | Meer rechten dan nodig; gepubliceerde evenementen zijn openbaar |
| Bij een onbekende uitkomst direct opnieuw maken | Kans op een dubbel concept |

## Gevolgen

- Een concept dat een redacteur weggooit, blijft in de planner op concept staan tot een beheerder het terugzet.
- Een activiteit met status concept of op de site is in de planner alleen te lezen.
- De rol `planner_api` leest en schrijft activiteiten, keuzelijsten en opdrachten, voegt rijen toe aan `taakrun` en `logregel`, en werkt van een token alleen `laatst_gebruikt_op` bij. Op accounts heeft ze niets.
- Lukt P3 niet, dan kost elke verbroken verbinding een handmatige controle.
- Een cursus kan deels op de site staan en blijft dan concept. Het dashboard toont per cursus hoeveel lessen een `wp_id` hebben.
- Krijgt een geplande tocht op de site alleen `clubtochten`, dan verdwijnt hij uit kalender en dashboard.
- `site_leeg` is nooit terecht: het venster bevat altijd de wekelijkse tochten.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Concept na 30 dagen: waarschuwing en terugzetten met de hand (besluit 2026-12-23), open vraag 1 vervalt; `BRON` voor hetzelfde image in ADR-017 |
| v1.2.0 | 2026-12-23 | Opdracht per les bij cursus en training, met `wp_id` en tijden per opdracht; wekelijkse tochten met alleen `clubtochten` (besluiten 2026-12-23), open vraag 2 beantwoord; open vragen 3 en 4 |
| v1.3.0 | 2026-12-23 | Categorie `clubtochten` bevestigd en toevoeging "les 2 van 4" in de titel (besluiten 2026-12-23); open vragen 3 en 4 vervallen |
| v1.4.0 | 2026-12-28 | Deels vastgesteld: image, grenzen en testopstelling voor ADR-017 (milestone 3, V3) |
