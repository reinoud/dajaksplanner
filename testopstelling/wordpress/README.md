# Testopstelling WordPress

WordPress met The Events Calendar, alleen op `127.0.0.1`, met verzonnen evenementen. Voor het lezen van evenementen
door de integratiecontainer (ADR-012, ADR-017). Er staan geen gegevens van Uit Dordrecht of dajaks.nl in.

## Starten

```bash
testopstelling/wordpress/start.sh
```

Het script start MariaDB en WordPress, installeert WordPress, The Events Calendar 6.18.7.1 (gecontroleerd met
`wp plugin verify-checksums`) en vijf verzonnen evenementen. Opnieuw draaien kan; wat er al is, blijft staan.
De API staat daarna op `http://127.0.0.1:8090/wp-json/tribe/events/v1/events`.

| Evenement | Categorie | Waarom |
|-----------|-----------|--------|
| Proeffestival & markt | `festival` | Hele dag; de titel komt als `&amp;` uit de API |
| Proefpop | `festival` en `dorpsfeest` | Twee dagen; de container stuurt hem één keer door |
| Proefdorp | `dorpsfeest` | Met tijden |
| Nachtproef | `dorpsfeest` | Eindigt na middernacht: `tot` is de volgende dag |
| Muziekproef | `muziek` | Een categorie die de container niet leest |

`braderie-en-jaarmarkt` bestaat en is leeg: een categorie zonder evenementen is geen storing.

## Evenementen voor het lezen van dajaks.nl

`planner.php` (draait in `start.sh`) voegt verzonnen evenementen toe voor `integratie-wordpress` (M4-03), met titels die al bestaan worden overgeslagen. De datums tellen van het huidige jaar: het venster van de container loopt van 1 januari van het vorige jaar tot 18 maanden vooruit.

| Evenement | Categorie | Waarom |
|-----------|-----------|--------|
| Proeftocht vóór het venster | `clubtochten` | Twee jaar geleden: valt voor het venster en komt niet mee |
| 🛶 🛶 Proeftocht & pauze | `clubtochten`, `toertochten` | Vorig jaar, in het venster; twee kano-tekens (niveau 2), `&` in de titel, HTML in de beschrijving, met locatie, organisator en tag |
| Proefdag hele dag | `testcategorie` | Twee dagen, hele dag |
| Proefles &amp; uitleg | `testcategorie` | `&amp;` in de titel zoals de site dat opslaat, met HTML in de beschrijving |
| Proeftocht na het venster | `clubtochten` | Over twee jaar: valt na het venster en komt niet mee |

`lege-proefcategorie` heeft geen evenementen en staat toch in de keuzelijst (`hide_empty=0`). De vijf evenementen hierboven komen bij de vijf van Uit Dordrecht: de container leest er acht in het venster.

## Accounts en keuzes voor de proeven van ADR-012

`start.sh` maakt ook twee accounts, een categorie, een tag, een locatie en een organisator aan, allemaal verzonnen.
`WP_ENVIRONMENT_TYPE` staat op `local`; zonder dat weigert WordPress applicatiewachtwoorden over http.

| Wat | Waarde |
|-----|--------|
| `planner-test` | rol Medewerker (contributor): het robotaccount van de container |
| `redacteur-test` | rol Redacteur (editor): publiceert in proef P4 |
| Categorie, tag | `testcategorie`, `testtag` |
| Locatie, organisator | "Testlocatie", "Testorganisator A" |

Het applicatiewachtwoord van `planner-test` bestaat alleen tijdens een proef: `proef.py` maakt het aan, houdt het in
het geheugen en verwijdert het aan het eind. Het staat nergens op schijf of in de uitvoer.

## De proeven draaien

```bash
uv run python testopstelling/wordpress/proef.py
```

Het script draait P1 tot en met P4 uit ADR-012 tegen `http://127.0.0.1:8090` (of `TESTWP_POORT`) en meldt per proef
GESLAAGD of MISLUKT met de reden; de exitcode is 0 als alle vier slagen. Het ruimt zijn proefconcepten aan het eind op
met wp-cli, zodat een tweede run schoon begint. Draai het opnieuw bij een nieuwe versie van The Events Calendar
(`TEC_VERSIE` in `compose.yml`, daarna `down -v` en `start.sh`).

## De concepten van de container proberen

```bash
uv run python testopstelling/wordpress/proef_concepten.py
```

Dit draait de echte code van `integratie-wordpress` (`maak_concepten`) tegen deze WordPress met het account `planner-test`
(M4-07, ADR-012). De planner is een nepserver in het script, want de routes van M4-06 bestaan nog niet. Het script
meldt per proef GESLAAGD of MISLUKT en geeft exitcode 0 als alles slaagt. C1: een concept met slug, kano-tekens en
keuzes; C2: "les 2 van 4"; C3: na een verloren antwoord vindt de volgende ronde het concept op slug en ontstaat er geen
tweede; C4: een 4xx is `mislukt` en de ronde stopt; C5: een hele dag zonder keuzes; C6: een fout wachtwoord meldt
niets. Het wachtwoord is een wegwerpwaarde in een tijdelijke map die verdwijnt; de concepten ruimt het script op.

## Lezen met de integratiecode

Het lezen door `integratie-wordpress` (zonder planner, alleen de uitkomst):

```bash
uv run python -c "from datetime import date; from integratie import wordpress; \
a, leeg = wordpress.lees('http://127.0.0.1:8090', date.today()); print(leeg, len(a[0][1]['activiteiten']), a[0][1]['keuzelijsten'])"
```

Het lezen door `integratie-uitdordrecht`:

```bash
uv run python -c "from datetime import date; from integratie import uitdordrecht; \
print(uitdordrecht.lees('http://127.0.0.1:8090', date.today(), ['festival', 'braderie-en-jaarmarkt', 'dorpsfeest']))"
```

Dat geeft vier evenementen in één aanroep.

## Wachtwoorden

De wachtwoorden van de database en van de gebruiker `beheer` zijn wegwerpwaarden (`wegwerp-alleen-lokaal`). Ze gelden
alleen in deze opstelling, die alleen op `127.0.0.1` luistert. Wie eigen waarden wil, zet `TESTWP_DB_WACHTWOORD` en
`TESTWP_BEHEER_WACHTWOORD` in een `.env` naast `compose.yml`; die staat niet in git. Kies ze vóór de eerste start: de
database bewaart het wachtwoord van de eerste keer. `TESTWP_POORT` kiest een andere poort dan 8090.

## Weggooien

```bash
docker compose -f testopstelling/wordpress/compose.yml down -v
```

## Versies

De images staan vast op tag en digest, The Events Calendar op versie in `compose.yml` (`TEC_VERSIE`). Werk ze met de
hand bij en draai daarna `start.sh` na `down -v`.
