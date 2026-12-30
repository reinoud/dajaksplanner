# Robottokens

Een robottoken geeft één integratiecontainer, zoals `integratie-rijksoverheid`, een eigen recht op de API van de planner (ADR-005). Er zijn alleen robottokens, geen persoonlijke tokens. De container `api` controleert ze bij elke aanroep (zie [Hoe de API een token controleert](#hoe-de-api-een-token-controleert)); `integratie-rijksoverheid` gebruikt het recht `vakanties:importeren` (zie [Integratiecontainers](integratiecontainers.md)); de uitrol op de server staat in [Installatie](installatie.md#integratiecontainers-op-de-server).

## Een token maken

Een token maak je op de server, in de container `web`:

```
docker compose exec web flask token robot test-rijksoverheid --recht vakanties:importeren
```

De opdracht toont de waarde (`djp_` gevolgd door 60 tekens) één keer. Zet hem direct in het geheim van de container; de database bewaart alleen een prefix en de SHA-256 van het token, dus niemand kan de waarde later terughalen. Is hij kwijt, maak dan een nieuw token en trek het oude in.

| Optie | Betekenis |
|-------|-----------|
| `--recht` | Minstens één, en één per keer opgeven: `site:importeren`, `concepten:verwerken`, `vakanties:importeren` of `evenementen:importeren` |
| `--whitelist` | Een reeks in CIDR waarvandaan het token werkt, zoals `10.207.0.0/24`; herhaalbaar. Zonder opgave geldt `KOPPELNET` (standaard `10.207.0.0/24`) |
| `--dagen` | De geldigheid, standaard 365 en hooguit 1095 (3 jaar) |

De opdracht weigert, met een uitleg: geen recht of een onbekend recht, een geldigheid buiten 1 tot en met 1095 dagen, een reeks breder dan /8 (IPv4) of /32 (IPv6) (zoals `0.0.0.0/0`), een IPv6-reeks die IPv4-adressen in IPv6-vorm bevat (`::ffff:0:0/96`; geef dan een IPv4-reeks op), een reeks met bits rechts van het masker (`10.207.0.5/24`), een naam die al bestaat (ook van een ingetrokken token) en een naam met andere tekens dan letters, cijfers, `-` en `_`. De naam is 2 tot 100 tekens. Naam, rechten en whitelist zijn daarna niet te wijzigen: vervang een token door een nieuw token met een nieuwe naam te maken en het oude in te trekken.

De opdracht schrijft de logregel `token.aangemaakt` (actor `cli`) met naam, rechten, whitelist en vervaldatum, nooit de waarde of de hash.

## Het scherm Tokens

Een beheerder opent **Tokens** bovenaan (`/tokens`). Het scherm toont per token de naam, de rechten, de whitelist, de vervaldatum, wanneer het laatst is gebruikt en de status: **Actief**, **Verlopen** of **Ingetrokken op** met het moment. Het scherm toont nooit de waarde of de hash. Een bewerker of kijker krijgt de melding dat ze hier geen rechten voor hebben.

Het scherm maakt geen tokens aan. Dat gaat alleen met de opdracht hierboven, omdat een token bij een container op de server hoort.

## Een token intrekken

1. Kies bij het token **Intrekken** en daarna de knop met de naam erop.
2. Is je inlog ouder dan 10 minuten, dan stuurt de planner je naar het inlogscherm. Na het inloggen kom je terug op Tokens met de melding dat je opnieuw bent ingelogd. Er is dan nog niets ingetrokken: kies Intrekken nog een keer.
3. De planner toont de melding "Het token ... is ingetrokken", en het token staat als **Ingetrokken op** in de lijst.

Vanaf de server kan het ook: `docker compose exec web flask token intrekken test-rijksoverheid`. Dat is bedoeld voor het geval niemand meer kan inloggen. Beide wegen schrijven de logregel `token.ingetrokken`, met de actor `cli` of het account.

Een ingetrokken token werkt direct niet meer en kan niet worden hersteld. Een tweede keer intrekken geeft een melding en schrijft geen tweede logregel.

## Wat de status toont

`/status` en `/status.json` (zie [Log en status lezen](log-en-status.md)) tonen onder **Robottokens** per token dat niet is ingetrokken de naam, de vervaldatum en wanneer het laatst is gebruikt (`Nog niet gebruikt` zolang er geen aanroep met het token is geslaagd). Er staat een waarschuwing als een token binnen 31 dagen verloopt ("Het robottoken ... verloopt binnen 31 dagen") of al is verlopen ("Het robottoken ... is verlopen"). Een verlopen token blijft waarschuwen tot je het intrekt of vervangt. De waarschuwing noemt alleen de naam, nooit de waarde.

## Hoe de API een token controleert

Een integratiecontainer stuurt het token mee als `Authorization: Bearer djp_...` naar het entrypoint `intern` van Traefik. Traefik laat alleen aanroepen van het netwerk `koppeling` door, zet de kop `X-Planner-Proxy` en remt (60 aanroepen per minuut per token, 300 per minuut per IP-adres). `api` controleert dan, in deze volgorde: de kop `X-Planner-Proxy` (anders 404), de grootte (boven 2 MB 413), het token, de vervaldatum, intrekking, het clientadres tegen de whitelist en het recht.

| Antwoord | Wanneer |
|----------|---------|
| 200 | Het token is geldig. `GET /api/v1/ik` toont naam, rechten en vervaldatum van het token zelf. `laatst_gebruikt_op` wordt bijgewerkt; een geslaagde aanroep schrijft geen logregel |
| 401 | Geen, een onbekend, verlopen of ingetrokken token, of een adres buiten de whitelist |
| 403 | Het token is geldig, maar mist het recht dat het endpoint vraagt |
| 404 | De kop `X-Planner-Proxy` ontbreekt of klopt niet, of het pad bestaat niet |
| 413 | De body is groter dan 2 MB |
| 429 | Traefik remt: meer dan 60 aanroepen per minuut per token of 300 per IP-adres; het antwoord noemt `Retry-After` |

De client leest nooit de reden van een 401 of 403. Het technische log (`/log`) krijgt wel een regel `api.geweigerd` met de tokennaam en de reden: `onbekend`, `verlopen`, `ingetrokken`, `ip` of `recht`. Een aanroep zonder bruikbaar token, of met een waarde die bij geen token hoort, staat daar als `onbekend token`, zonder waarde. Een aanroep zonder geldige `X-Planner-Proxy` komt niet in het log. Het adres waartegen de whitelist toetst, komt van Traefik (`PROXY_HOPS=1`); een `X-Forwarded-For` van de client telt niet.

## Bewaren

Een ingetrokken of verlopen token blijft in de tabel `robottoken` staan, zonder opschoning, zodat de naam niet opnieuw te gebruiken is en het log naar een bestaand token verwijst. De rij bevat geen persoonsgegevens en geen waarde. ADR-006 noemt geen bewaartermijn voor tokens; de logregels erover gaan na 5 jaar weg.

## Rechten van de databaserol

De migratie `0012_robottoken` geeft `planner_web` lezen en toevoegen op `robottoken`, en bijwerken alleen van de kolom `ingetrokken_op`. Toevoegen is nodig voor `flask token robot` in `web`; geen route van `web` voegt een token toe. Verwijderen kan niet. `planner_taken` heeft geen enkel recht op de tabel. Terugdraaien (`alembic downgrade 0011`) verwijdert de tabel, met alle tokens.

De migratie `0014_api_rol` geeft `planner_api` alleen wat de API nu gebruikt: `robottoken` lezen en alleen `laatst_gebruikt_op` bijwerken, aan `logregel` toevoegen (met lezen van alleen `id` en `tijdstip`, voor het resultaat van de INSERT) en `alembic_version` lezen, voor `/health/ready`. De migratie `0015_api_vakanties` voegt daar de rechten voor de import van vakanties aan toe: `vakantie` lezen (per kolom, zonder `id`), toevoegen met `herkomst` en `bron_sleutel`, en alleen `naam`, `van` en `tot` bijwerken; aan `taakrun` toevoegen en `id` lezen. `herkomst` en `bron_sleutel` bijwerken en verwijderen kan de API niet. Rechten op evenementen kwamen met M3-05 (`0016`). De migratie `0018_site_lezen` geeft `planner_api` per kolom wat het lezen van de site nodig heeft: `activiteit` lezen, toevoegen en bijwerken van de kolommen die de lezing zet (geen verwijderen), `keuze` vervangen (toevoegen en verwijderen) en `leesverzoek` lezen en verwijderen; zie [Integratiecontainers](integratiecontainers.md#de-site-dajaksnl-lezen-kant-van-de-planner). De migratie stopt met een melding als de rol `planner_api` ontbreekt (zie [Databaserollen](installatie.md#databaserollen)). Terugdraaien naar de vorige revisie neemt alle rechten van de rol terug; de rol zelf blijft bestaan.
