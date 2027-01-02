# Beoordeling van de koppeling met WordPress

**Versie:** v0.1.2 · **Datum:** 2027-01-02 · **Issue:** #168 (M4-10)

Loop deze route zelf na op de dev-stack met de lokale WordPress (`testopstelling/wordpress/`), vóór de uitrol op de server (#169) en het proefconcept op dajaks.nl (#170). Ze toetst het account Medewerker, het applicatiewachtwoord en de conceptstroom van `integratie-wordpress` (ADR-012). De uitleg staat in `integratiecontainers.md`. Niets in deze route raakt dajaks.nl of de server.

## Voorbereiding

1. Controleer met `cut -d= -f1 .env` dat `.env` de sleutels `DB_API_WACHTWOORD` en `API_PROXY_GEHEIM` heeft. `WP_GEBRUIKER` en `WP_WACHTWOORD_BESTAND` komen pas in blok C.
2. Start de testopstelling met `testopstelling/wordpress/start.sh` als `http://127.0.0.1:8090` niet antwoordt. Noteer na stap 5 het aantal evenementen: `wp post list --post_type=tribe_events --post_status=any --format=count`. Blok F vergelijkt daarmee.
3. Bouw en start de stack: `docker compose -f compose.dev.yml up --build -d`; daarna, als aparte opdracht, `docker compose -f compose.dev.yml --profile integratie up --build -d --no-deps integratie-wordpress`. Noem altijd de dienstnaam: zonder dienstnaam start Docker ook de twee andere integratiecontainers, die hun tokenbestand missen. De stack moet op migratie 0021 staan (`/status`, "Migratieversie"). `secrets/api_token_wordpress` hoort bij een token met de rechten `site:importeren` en `concepten:verwerken`; zie **Tokens** (Bram).
4. Bram (beheerder), Wies (bewerker) en Kees (kijker) moeten kunnen inloggen, elk in een eigen browser of profiel (`flask gebruiker seed`, zie `lokaal-starten.md`).
5. Zet de hulpfuncties klaar en zet de knop aan. Hij staat standaard uit (ADR-009); de omgevingsvariabele geldt alleen in deze terminal.

```
dc() { docker compose -f compose.dev.yml "$@"; }
wp() { docker compose --progress quiet -f testopstelling/wordpress/compose.yml run --rm -T cli wp "$@"; }
U=http://127.0.0.1:8090/wp-json
export CONCEPTEN_INGESCHAKELD=aan
dc up -d --no-deps web
```

De route maakt verzonnen activiteiten en concepten; blok F ruimt ze op. Vink het vakje af of schrijf op wat je zag. Meldingen staan tussen aanhalingstekens.

## A. Het account en het applicatiewachtwoord

Open WordPress op `http://127.0.0.1:8090/wp-admin` als `beheer` (het wachtwoord staat in `testopstelling/wordpress/README.md`). Het scherm is Engelstalig.

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| A1 | Twee losse opdrachten: `wp user get planner-test --field=roles`; `wp user list-caps planner-test \| grep -c publish` | `contributor` en `0`: het account kan schrijven (`edit_posts`) maar niet publiceren. Bij **Users** staat de rol als "Contributor". | [ ] |
| A2 | **Users**, `planner-test`, **Edit**. Bij **Application Passwords** vul je `planner` in en kies je **Add New Application Password**. Plak het wachtwoord (het staat één keer in beeld) onzichtbaar in een variabele: `read -rs WW` en dan Enter. Zonder scherm: `WW=$(wp user application-password create planner-test planner --porcelain)`. | `echo ${#WW}` geeft 29 (zes groepen van vier tekens met spaties; 24 zonder). Bij **Application Passwords** staat `planner`. | [ ] |
| A3 | Zet de aanroep klaar: `wpapi() { curl -s -w ' %{http_code}\n' -K <(printf 'user = "planner-test:%s"\n' "$WW") "$@"; }`, daarna `wpapi "$U/wp/v2/users/me?_fields=id,name"` | `{"id":2,"name":"planner-test"} 200`. Het wachtwoord staat niet in je geschiedenis: de aanroep haalt het uit de variabele. | [ ] |
| A4 | Publiceren lukt niet: `wpapi -X POST -H 'Content-Type: application/json' -d '{"title":"Proefstatus","status":"publish","start_date":"2027-06-01 10:00:00","end_date":"2027-06-01 12:00:00"}' "$U/tribe/events/v1/events?_fields=id,status"` | `{"id":<nummer>,"status":"pending"} 201`. WordPress maakt er een concept in afwachting van, geen gepubliceerd evenement. Bij **Events** staat het als "Pending". | [ ] |
| A5 | Zie je de concepten van anderen niet? `ANDER=$(wp post create --post_type=tribe_events --post_status=draft --post_author=3 --post_title='Proefconcept van een ander' --porcelain)`; daarna `wpapi "$U/wp/v2/tribe_events?status=draft,pending&context=edit&_fields=id,status"`; daarna `wpapi "$U/wp/v2/tribe_events/$ANDER?context=edit&_fields=id"` | De lijst heeft alleen het concept van A4: `[{"id":<nummer>,"status":"pending"}] 200`. Het concept van de ander geeft "rest_forbidden_context" met `403`. Ruim op met `wp post delete $ANDER <nummer van A4> --force`. | [ ] |
| A6 | Trek het wachtwoord in: bij `planner` kies je **Revoke** en bevestig je. Herhaal `wpapi "$U/wp/v2/users/me?_fields=id"`. | `{"code":"incorrect_password","message":"The provided password is an invalid application password.",...} 401`. Maak daarna met A2 een nieuw wachtwoord voor blok C. | [ ] |

## B. De opdracht klaarzetten

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| B1 | Wies kiest **Kalender**, **Activiteit toevoegen** en maakt `Proefstroom tocht & pauze`: commissie `Proefcommissie`, soort Overig, 18 september 2027 van 10:00 tot 12:00, niveau 2, beschrijving `Kom mee op de proeftocht. [gallery] Tot dan & graag een tas mee.`, bij **Voor WordPress** categorie Testcategorie, tag Testtag, locatie Testlocatie en organisator Testorganisator A. Daarna `Proefstroom cursus`: soort Cursus beginners, variant zaterdag, eerste les 2 oktober 2027 (de tijden volgen de variant: 09:00 tot 12:00), niveau 1, dezelfde keuzes. | "De activiteit is toegevoegd." Beide staan op idee. | [ ] |
| B2 | Wies kiest bij beide **Zet op klaar**. | "De activiteit staat nu op klaar." | [ ] |
| B3 | Wies en Kees openen `/klaar-voor-de-site`. | "Je hebt hier geen rechten voor." | [ ] |
| B4 | Bram opent **Klaar voor de site**, kiest beide activiteiten en de knop "Zet de gekozen activiteiten klaar als concept". | "2 activiteit(en) klaargezet: 5 nieuwe en 0 heropende opdracht(en). Overgeslagen: 0." Onder **Opdrachten voor concepten** staat de tocht met Les "Geen" en de cursus met "1 van 4" tot "4 van 4", elk met een kenmerk van 16 tekens en de stand "Open, de container pakt haar op". | [ ] |
| B5 | Bram opent **Status**. | Bij **Concepten naar WordPress** staat "aan"; bij **Opdrachten voor concepten** "5 open, 0 mislukt, 0 onzeker" (op een schone database). | [ ] |

## C. Het wachtwoord in de container

Zet in `.env` (met een editor, nooit met `cat`):

```
WP_GEBRUIKER=planner-test
WP_WACHTWOORD_BESTAND=./secrets/wp_app_wachtwoord
```

Maak het bestand leeg aan en start de container opnieuw: `mkdir -p secrets && chmod 0700 secrets && : > secrets/wp_app_wachtwoord && chmod 0600 secrets/wp_app_wachtwoord`, daarna `dc --profile integratie up -d --no-deps integratie-wordpress`. De container probeert elke minuut opnieuw; wacht tussen de stappen 70 seconden en lees dan `dc logs --since 80s integratie-wordpress`.

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| C1 | Laat het bestand leeg. `wp post list --post_type=tribe_events --post_status=draft,pending --format=count` | `0`. De container leest alleen; het log noemt het wachtwoord niet. De opdrachten van B4 blijven open. | [ ] |
| C2 | Twee regels: `printf 'eerste regel\ntweede regel\n' > secrets/wp_app_wachtwoord` | "Het wachtwoordbestand is onbruikbaar: het hoort één regel te zijn". | [ ] |
| C3 | Een fout wachtwoord: `printf '%s' 'abcd efgh ijkl mnop qrst uvwx' > secrets/wp_app_wachtwoord` | "Opdracht <nummer>: WordPress gaf geen bruikbaar antwoord" voor de oudste open opdracht. Er komt geen concept. Zet de opdracht daarna 11 minuten terug: `dc exec -T db psql -U planner -d planner -c "UPDATE opdracht SET geopend_op = now() - interval '11 minutes' WHERE id = (SELECT min(id) FROM opdracht WHERE uitkomst IS NULL)"`. Bram ziet op **Status** de waarschuwing "1 opdracht voor een concept is al langer dan 10 minuten open." | [ ] |
| C4 | Het nieuwe wachtwoord, zonder herstart: `printf '%s' "$WW" > secrets/wp_app_wachtwoord` | Binnen een minuut vijf keer "Resultaat doorgegeven: opdracht <nummer> gelukt, status 200". De waarschuwing van C3 is weg. | [ ] |
| C5 | Het wachtwoord staat nergens, twee losse opdrachten: `dc --profile integratie logs \| grep -c -F -f secrets/wp_app_wachtwoord`; `dc exec -T db pg_dump -U planner -d planner -t logregel -t taakrun -t opdracht \| grep -c -F -f secrets/wp_app_wachtwoord` | Twee keer `0`. Een melding of een `taakrun` noemt het wachtwoord ook niet. | [ ] |

## D. Het concept en de status

Noteer het kenmerk van de tocht uit **Klaar voor de site** (16 tekens). De planner bewaart het zonder voorvoegsel; de slug in WordPress is `planner-` plus het kenmerk. Na D1 haal je het WordPress-ID van de tocht op, dat D2, D3 en D7 gebruiken:

```
K=<kenmerk van de tocht>
ID=$(wp post list --post_type=tribe_events --post_status=draft --name=planner-$K --field=ID)
echo $ID
```

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| D1 | `wp post list --post_type=tribe_events --post_status=draft --fields=ID,post_title,post_status,post_name` | Vijf concepten met status `draft`. De tocht heet "🛶 🛶 Proefstroom tocht &amp; pauze" (twee kano-tekens, `&amp;` is hoe WordPress `&` bewaart), de lessen "🛶 Proefstroom cursus, les 1 van 4" tot "les 4 van 4". De slug is `planner-` plus het kenmerk. | [ ] |
| D2 | Vier losse opdrachten: `wp post term list $ID tribe_events_cat post_tag --fields=term_id,name`; `wp post meta get $ID <sleutel>`, één keer voor elk van `_EventVenueID`, `_EventOrganizerID` en `_EventStartDate`; `wp post get $ID --field=post_author` | Testcategorie en Testtag, locatie en organisator zoals gekozen (id 9 en 10 in de testopstelling), start `2027-09-18 10:00:00`. Auteur `2`: `planner-test`. | [ ] |
| D3 | Twee losse opdrachten: `wp post get $ID --field=post_content`; `wpapi "$U/wp/v2/tribe_events/$ID?context=edit&_fields=content.rendered"` | `Kom mee op de proeftocht. &#091;gallery] Tot dan &amp; graag een tas mee.` WordPress schrijft `&#091;`. `content.rendered` bevat `&#091;gallery]` binnen `<p>` en geen galerij-HTML: de shortcode wordt niet uitgevoerd (#207). | [ ] |
| D4 | Bram opent **Klaar voor de site**, **Status** en de startpagina. | Alle opdrachten van B4 staan op "Concept staat in WordPress". **Status** toont "0 open, 0 mislukt, 0 onzeker" en geen waarschuwing over concepten. De startpagina toont bij **Cursussen en trainingen op de site** "Proefstroom cursus" met "4 van 4 lessen op de site": ook een concept telt mee. | [ ] |
| D5 | De enige schrijfaanroep: `docker logs --since 30m planner-testwp-wordpress-1 2>&1 \| grep Python-urllib \| grep -oE '"(GET\|POST\|PUT\|PATCH\|DELETE) [^ ?]*' \| sort \| uniq -c` | Per concept één `POST /wp-json/tribe/events/v1/events` (vijf), de rest `GET`. Geen `PUT`, `PATCH` of `DELETE`. | [ ] |
| D6 | Heropen zonder tweede concept. Maak een verloren antwoord na: `dc exec -T db psql -U planner -d planner -c "UPDATE opdracht SET uitkomst = 'onzeker', reden = 'site_onleesbaar', wp_id = NULL WHERE kenmerk = '$K'"` (zonder `planner-`). Bram kiest bij de tocht **Opnieuw openen**. | Eerst de stand "Onzeker: het antwoord van de site was onbruikbaar" en op **Status** "1 opdracht voor een concept is onzeker." Na het heropenen "De opdracht staat weer open, met hetzelfde kenmerk." Binnen een minuut "Resultaat doorgegeven: opdracht <nummer> gelukt, status 200". `wp post list --post_type=tribe_events --post_status=any --name=planner-$K --format=count` geeft `1` en het concept heeft hetzelfde ID als in D1. | [ ] |
| D7 | Publiceer met `wp post update $ID --post_status=publish`. Bram kiest **Lees de site nu**. | "De lezing is aangevraagd. De container leest de site binnen een minuut." Daarna toont de pagina van de tocht de status "Op de site" en staat de tocht niet meer onder **Opdrachten voor concepten**. | [ ] |
| D8 | Bram opent de pagina van de cursus en kiest **Zet terug op klaar**. Daarna kiest hij de cursus opnieuw op **Klaar voor de site**. Tel na twee minuten de nieuwe `POST`'s: `docker logs --since 3m planner-testwp-wordpress-1 2>&1 \| grep Python-urllib \| grep -c 'POST /wp-json/tribe'`. | "De activiteit staat weer op klaar. Kies haar op Klaar voor de site om haar opnieuw te sturen." en daarna "1 activiteit(en) klaargezet: 0 nieuwe en 4 heropende opdracht(en). Overgeslagen: 0." Binnen een minuut vier keer "Resultaat doorgegeven: opdracht <nummer> gelukt, status 200", zonder nieuwe `POST` (ADR-012, Concept dat blijft liggen): de telling geeft `0`. De lijst van D1 toont nog vier lessen met dezelfde ID's. | [ ] |

## E. De grens van drie POST's

Dit blok laat WordPress elke `POST` naar de Events-API weigeren met een 503, zodat de container niets kan maken (#206). Het zoeken gaat gewoon door.

```
docker compose --progress quiet -f testopstelling/wordpress/compose.yml run --rm -T --entrypoint sh cli -c 'mkdir -p wp-content/mu-plugins && cat > wp-content/mu-plugins/proef-storing.php' <<'PHP'
<?php
add_filter('rest_pre_dispatch', function ($r, $s, $req) {
    if ($req->get_method() === 'POST' && $req->get_route() === '/tribe/events/v1/events') {
        return new WP_Error('proef', 'proef', ['status' => 503]);
    }
    return $r;
}, 10, 3);
PHP
```

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| E1 | Wies maakt `Proefstroom storing` (commissie `Proefcommissie`, soort Overig, 6 november 2027, 10:00 tot 12:00, categorie Testcategorie) en zet haar op klaar; Bram kiest haar. Wacht vier minuten. | Het log heeft twee keer "Opdracht <nummer>: WordPress gaf geen bruikbaar antwoord" en daarna "Resultaat doorgegeven: opdracht <nummer> onzeker, status 200". | [ ] |
| E2 | Tel de `POST`'s: `docker logs --since 6m planner-testwp-wordpress-1 2>&1 \| grep Python-urllib \| grep -c 'POST /wp-json/tribe/events/v1/events HTTP/1.1" 503'`. Wacht nog een minuut en tel opnieuw. Zoek: `wp post list --post_type=tribe_events --post_status=any --s='Proefstroom storing' --format=count`. | Beide keren `3`: er komt geen vierde `POST`. De zoekopdracht geeft `0`. Bram ziet "Onzeker: het antwoord van de site was onbruikbaar" en op **Status** "1 opdracht voor een concept is onzeker." | [ ] |
| E3 | Haal de storing weg met `docker compose --progress quiet -f testopstelling/wordpress/compose.yml run --rm -T --entrypoint sh cli -c 'rm wp-content/mu-plugins/proef-storing.php && rmdir wp-content/mu-plugins'`. Bram kiest **Opnieuw openen**. | Binnen een minuut "Resultaat doorgegeven: opdracht <nummer> gelukt, status 200". Het zoeken uit E2 geeft nu `1`: één concept `planner-<kenmerk>`. | [ ] |

## F. Opruimen

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| F1 | Trek het wachtwoord in: `wp user application-password delete planner-test --all`. | "Success: Deleted all application passwords." Een aanroep met `wpapi` geeft `401`. | [ ] |
| F2 | `rm secrets/wp_app_wachtwoord`. Haal de twee regels `WP_GEBRUIKER` en `WP_WACHTWOORD_BESTAND` uit `.env`. `unset WW CONCEPTEN_INGESCHAKELD`, daarna `dc up -d --no-deps web` en `dc --profile integratie up -d --no-deps integratie-wordpress`. | Het bestand is weg en `cut -d= -f1 .env` toont de twee sleutels niet meer. **Klaar voor de site** meldt "Concepten klaarzetten staat uit". De container leest alleen. | [ ] |
| F3 | Verwijder de proefconcepten uit WordPress: `wp post delete $(wp post list --post_type=tribe_events --post_status=any --s='Proefstroom' --field=ID) --force`. | "Success: Deleted post <nummer>." voor elk proefconcept. `wp post list --post_type=tribe_events --post_status=any --format=count` geeft het aantal dat je in de Voorbereiding noteerde. | [ ] |
| F4 | Verwijder pas na F3 de proefactiviteiten uit de planner; andersom kan een lezing van de gepubliceerde tocht een nieuwe activiteit maken. Ze staan op concept of op de site en zijn in het scherm alleen te lezen: `dc exec -T db psql -U planner -d planner -c "DELETE FROM opdracht WHERE activiteit_id IN (SELECT id FROM activiteit WHERE naam LIKE 'Proefstroom%')" -c "DELETE FROM activiteit WHERE naam LIKE 'Proefstroom%'"` | `DELETE 6` en `DELETE 3`: de opdrachten van de tocht, de vier lessen en de storing, en de drie activiteiten. | [ ] |

De logregels van de route blijven in **Log** staan; het log is alleen toe te voegen.

## De uitkomst vastleggen

Zet de uitkomst als commentaar in #168: per blok het aantal stappen ok en de nummers van de afwijkingen, en welke stappen je hebt overgeslagen. Maak per afwijking een eigen issue met label `bug` en één ernstlabel: `ernst:hoog`, `ernst:middel` of `ernst:laag`. Noem de stap en wat je zag, zonder wachtwoorden, tokens of serverpaden. `ernst:hoog` blokkeert M4-11 (#169) tot het is opgelost.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v0.1.2 | 2027-01-02 | #211: ID en kenmerk in blok D als variabelen `$ID` en `$K`, kenmerk zonder `planner-` in de database, losse opdrachten met een puntkomma gescheiden in Voorbereiding 3, A1, A5, C5, D2 en D3 |
| v0.1.1 | 2027-01-02 | Na de review van Sentinel: A5 alleen concepten, D7 zoals de code werkt, D8 Zet terug op klaar, opruimen eerst in WordPress, telling vooraf noteren, tijden van de cursus |
| v0.1.0 | 2026-12-31 | Eerste versie, voor #168 (M4-10) |
