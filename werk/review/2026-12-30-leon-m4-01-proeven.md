# M4-01 Proeven P1 tot en met P4 op de lokale WordPress

Datum: 2026-12-30. Issue #159. Opsteller: Leon. Bron: ADR-012 v1.5.0 (deel Concepten, tabel Proeven).

## Uitkomst

Alle vier de proeven slagen, ook na `down -v` en een nieuwe `start.sh`, en bij een tweede run achter elkaar. Het deel Concepten van ADR-012 kan blijven staan, met vier aanvullingen voor M4-06 en M4-07 (zie Bevindingen voor de bouw). Er is geen alternatief uit de tabel Proeven nodig.

Versies: WordPress 6.9.4 (image `wordpress:6.9-php8.3-apache`), The Events Calendar 6.18.7.1, MariaDB 11.8, PHP 8.3.

Opstelling en herhalen: `testopstelling/wordpress/start.sh`, daarna `uv run python testopstelling/wordpress/proef.py` (zie README daar). Het applicatiewachtwoord is een wegwerpwaarde in het geheugen van het script; het staat niet in dit rapport.

## Per proef

| Proef | Uitkomst |
|-------|----------|
| P1 | Geslaagd. `planner-test` (Medewerker) maakt een concept met categorie, tag, locatie en organisator. Publiceren lukt niet: WordPress antwoordt 201 met status `pending`. |
| P2 | Geslaagd. `post_name` en het antwoord tonen `planner-0123456789abcdef`. |
| P3 | Geslaagd, met het kernendpoint van WordPress en niet met dat van The Events Calendar. |
| P4 | Geslaagd. De redacteur publiceert; lezen zonder inlog vindt hetzelfde id; de slug blijft gelijk. |

### P1

Verzoek (keuzes als `wp_id`, zie bevinding 1):

```
POST /wp-json/tribe/events/v1/events   (Basic-auth planner-test)
{"title": "Proefconcept", "status": "draft", "slug": "planner-0123456789abcdef",
 "start_date": "2027-07-18 10:00:00", "end_date": "2027-07-18 12:00:00",
 "categories": [6], "tags": [7], "venue": 9, "organizer": [10], ...}
-> 201 {"id": 11, "status": "draft", "slug": "planner-0123456789abcdef",
        "categories": [{"id": 6, ...}], "tags": [{"id": 7, ...}], "venue": {"id": 9, ...}, "organizer": [{"id": 10, ...}]}
```

Hetzelfde verzoek met `"status": "publish"`: `201` met `"status": "pending"`. Er is dus geen 403: WordPress zet het concept stilletjes terug naar "wacht op beoordeling". De container moet de status uit het antwoord lezen en niet uitgaan van een foutcode. `draft` en `pending` zijn beide "nog niet gepubliceerd"; de container vraagt altijd `draft`, dus dit geldt alleen als het ontwerp ooit publiceren probeert.

### P2

In de database (`wp post get --field=post_name`) en in het antwoord staat `planner-0123456789abcdef`. WordPress laat een opgegeven slug dus staan bij `draft`. Bij `pending` is de slug leeg (antwoord `""`, database leeg); dat speelt niet voor concepten met `status: draft`.

### P3

```
GET /wp-json/wp/v2/tribe_events?slug=planner-0123456789abcdef&status=any&context=edit&_fields=id,slug,status,author
(Basic-auth planner-test) -> 200 [{"id": 11, "slug": "planner-0123456789abcdef", "status": "draft", "author": 2}]
```

Een concept van een ander account met dezelfde slug (door wp-cli aangemaakt) staat er niet bij: een Medewerker ziet alleen zijn eigen concepten. Alleen lezende aanroepen; het account doet geen update of delete.

Het slug-filter van The Events Calendar werkt niet: `GET /tribe/events/v1/events?slug=...` negeert de parameter en geeft alle gepubliceerde evenementen plus de eigen concepten. Met `status=draft` en een datumvenster geeft het wel alleen de eigen concepten, maar een venster is nodig en een slug-filter ontbreekt. Voor stap 1 van de container is het kernendpoint dus het juiste. Een concept dat buiten een datumvenster valt, vindt het ook.

### P4

```
GET /wp-json/tribe/events/v1/events?start_date=...&end_date=...   (zonder inlog)
voor publiceren: id 11 niet aanwezig
wp --user=redacteur-test post update 11 --post_status=publish
daarna: id 11 aanwezig, slug "planner-0123456789abcdef"
```

## Bevindingen voor de bouw (M4-06, M4-07)

1. **Keuzes als getallen sturen.** `categories`, `tags`, `venue` en `organizer` nemen `wp_id`'s aan. Een slug of naam als tekst in `tags` maakte een nieuwe tag met de naam "7" aan (The Events Calendar zet de slug om naar een id en gebruikt dat daarna als naam). Dat past bij het ontwerp, want de planner bewaart keuzes als `wp_id`, maar de container moet ze als `int` sturen en nooit als tekst.
2. **Zoeken op slug via `wp/v2/tribe_events`**, met `status=any` (of `draft,pending`) en `context=edit`. Het antwoord geeft `id` en `status`. Foundation past stap 1 van Concepten daarop aan.
3. **Dubbele slugs bij concepten.** WordPress maakt een slug van een concept niet uniek: twee concepten met dezelfde slug kunnen naast elkaar bestaan (zo ontstond in een verkenning een tweede concept). Pas bij publiceren krijgt het tweede `-2`. Het ontwerp beschermt dat al met stap 1 (eerst zoeken); een tweede opdracht met hetzelfde kenmerk bestaat niet. Zo houdt de planner zijn eigen contract (Geen dubbel concept) overeind, niet WordPress. Bij een redacteur die een concept publiceert terwijl een ander concept dezelfde slug heeft, wordt het `-2`; ook dan blijft het `wp_id` het koppelmiddel (P4).
4. **Beschrijving.** De beschrijving komt terug in `<p>`-tags; HTML-gecodeerde tekens blijven gecodeerd.

## Wat is niet gecontroleerd

- Alleen versie 6.18.7.1 van The Events Calendar en WordPress 6.9.4; `proef.py` herhaalt dat bij een nieuwe versie.
- Gedrag op dajaks.nl (andere plugins, andere rollen, beveiligingsplugins die de REST API beperken): pas bij het proefconcept op de site.
- Of een Medewerker op dajaks.nl dezelfde `tribe_venue`- en `tribe_organizer`-id's mag koppelen: lokaal slaagt het met bestaande id's; nieuwe locaties of organisatoren maakt het account niet aan.
- De volledige pytest-suite is niet gedraaid; er is geen applicatiecode gewijzigd.
