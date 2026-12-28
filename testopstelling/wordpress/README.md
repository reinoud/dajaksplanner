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

## Lezen met de integratiecode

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
