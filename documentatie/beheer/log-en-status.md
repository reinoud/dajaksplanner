# Log en status lezen

Alleen een beheerder ziet het technische log en de statuspagina. Bewerkers en kijkers krijgen de melding dat ze hier geen rechten voor hebben. Log in en kies bovenaan **Log** of **Status**.

## Technisch log (`/log`)

Het technische log toont wat er met accounts en de worker gebeurt: uitnodigingen, inlogs, blokkades, rolwijzigingen, het maken en intrekken van robottokens (`token.aangemaakt`, `token.ingetrokken`), een geweigerde aanroep van de API (`api.geweigerd`, met de tokennaam en de reden, zie [Robottokens](tokens.md#hoe-de-api-een-token-controleert)) en de dagelijkse opschoning. Wijzigingen aan activiteiten, vakanties, evenementen, feestdagen, tochten en vaste activiteiten staan in het planningslog (`/planningslog`, hieronder), niet hier.

- De nieuwste regel staat bovenaan. Elke pagina heeft 50 regels; **Ouder** en **Nieuwer** bladeren.
- Een regel toont tijdstip (in de tijdzone van de installatie), wie het deed, de actie, de verwijzingen (zoals `gebruiker:4`) en de gegevens met oud en nieuw. Een wachtwoord, TOTP-geheim, token of organisator staat nooit in het log, alleen "gewijzigd".
- Logregels gaan na 5 jaar weg, bij de dagelijkse opschoning.

## Planningslog (`/planningslog`)

Bewerkers en beheerders lezen het planningslog: de acties `activiteit.*`, `vaste_activiteit.*`, `vakantie.*`, `evenement.*`, `feestdag.*`, `tocht.*` en `idee.aangevuld` (aantallen). De kijker krijgt de melding dat ze hier geen rechten voor hebben. Het scherm werkt als het technische log: nieuwste regel bovenaan, 50 regels per pagina, **Ouder** en **Nieuwer**.

- Het filter **Vaste gegevens door bewerkers** toont regels met de rol bewerker bij het schrijven (`logregel.actor_rol`) en een actie op vaste activiteiten, vakanties, evenementen of feestdagen. Wijzigt later de rol van een account, dan blijft de rol op de oude regels staan. Regels van voor migratie 0010 en regels van een taak, token of cli hebben geen rol en vallen buiten het filter.
- Onder een activiteit staat haar eigen log, op de verwijzing `activiteit:<id>`, voor bewerker en beheerder.
- Logregels gaan na 5 jaar weg, ook deze.

## Status (`/status` en `/status.json`)

`/status` is de pagina, `/status.json` dezelfde gegevens voor een script. Beide vragen een beheerder die is ingelogd. Voor een monitor zonder account bestaat `/health/ready`.

| Onderdeel | Betekenis |
|-----------|-----------|
| Applicatieversie | De versie van het image (`APP_VERSIE`) |
| Databaseversie | De versie van PostgreSQL |
| Migratieversie | De stand van de database; moet gelijk zijn aan de versie die de applicatie verwacht |
| Hartslag van de worker | Het laatste tijdstip waarop de worker liet weten dat hij draait |
| Laatste opschoning | Wanneer ze draaide en of ze slaagde, met de aantallen in het JSON |
| Laatste lezing vakanties | Wanneer de laatste aanroep van `integratie-rijksoverheid` kwam, of ze slaagde, en bij een mislukte lezing de reden; in het JSON onder `laatste_lezing_vakanties` (`gestart_op`, `status`, `aantallen`, `reden`). De aantallen (nieuw, bijgewerkt, overgeslagen, ongeldig) zijn die van de laatste aanroep, dus van het laatste schooljaar. `Nog niet gelezen` zolang de container niet heeft doorgegeven |
| Laatste lezing evenementen | Hetzelfde voor `integratie-uitdordrecht`, in het JSON onder `laatste_lezing_evenementen`. De aantallen zijn die van de laatste aanroep |
| Laatste lezing site | Hetzelfde voor `integratie-wordpress` (de runs `lezen_wordpress`), in het JSON onder `laatste_lezing_site`. De aantallen zijn `ontvangen`, `nieuw`, `bijgewerkt`, `gepubliceerd`, `verdwenen` en `ongeldig`. Zie [Integratiecontainers](integratiecontainers.md#de-site-dajaksnl-lezen-kant-van-de-planner) |
| Concepten naar WordPress | De stand van `CONCEPTEN_INGESCHAKELD` (`aan` of `uit`, standaard `uit`) |
| Opdrachten voor concepten | Het aantal open, mislukte en onzekere opdrachten van activiteiten die op concept staan; in het JSON onder `concepten` (`open`, `mislukt`, `onzeker`, `open_te_lang`, `te_lang_op_concept`). Een opdracht van een activiteit die is teruggezet op klaar telt niet mee |
| Robottokens | Per token dat niet is ingetrokken: naam, vervaldatum en laatst gebruikt (zie [Robottokens](tokens.md)); in het JSON onder `robottokens`, zonder waarde of hash |

Onder de titel staan de waarschuwingen, of "Geen waarschuwingen".

| Waarschuwing | Wat het betekent en wat je doet |
|--------------|---------------------------------|
| De worker heeft langer dan 2 minuten geen hartslag | De worker draait niet of kan de database niet bereiken. Kijk met `docker compose logs worker` en start hem opnieuw. Dezelfde grens gebruikt `flask taken gezond` |
| De laatste opschoning is mislukt | De run staat in `taakrun` met een vaste omschrijving; de foutklasse staat in het containerlog van de worker. De opschoning probeert pas de volgende dag opnieuw |
| N accounts hebben een TOTP-geheim dat niet past bij de huidige `TOTP_SLEUTEL` | `TOTP_SLEUTEL` in `.env` is gewijzigd of kwijt. Die accounts kunnen niet inloggen met een code en de pogingen tellen mee voor de blokkade. Zet de oude sleutel terug en start `web` opnieuw. Kan dat niet, geef de gebruikers dan een herstellink (zie Installatie, `TOTP_SLEUTEL`). De melding toont geen namen |
| Het robottoken X verloopt binnen 31 dagen, of is verlopen | Maak een nieuw token (`flask token robot`, zie [Robottokens](tokens.md)), zet de waarde in de container en trek het oude token in. Een verlopen token waarschuwt tot je het intrekt |
| De laatste lezing van de vakanties is mislukt (reden) | De reden staat in de tekst: `site_onbereikbaar` (de rijksoverheid antwoordt niet of met een 5xx), `site_geweigerd` (een andere status dan 200 of 404, ook een omleiding), `site_onleesbaar` (het antwoord is geen geldige lijst van vakanties) of `site_leeg` (geen schooljaar, of een schooljaar zonder vakantie voor midden). Er is niets veranderd; de container probeert het de volgende dag opnieuw. Zie [Integratiecontainers](integratiecontainers.md) |
| De vakanties zijn langer dan 3 dagen niet gelezen | De container draait niet, kan de planner niet bereiken of zijn token is verlopen of ingetrokken. Kijk met `docker compose logs integratie-rijksoverheid` en controleer het token op `/tokens` |
| De laatste lezing van de evenementen is mislukt (reden) | Dezelfde redenen als bij de vakanties, behalve `site_leeg`: een lezing zonder evenementen telt als geslaagd, met nul aantallen. `site_geweigerd` is ook een onbekende categorie. Zie [Integratiecontainers](integratiecontainers.md#evenementen-van-uit-dordrecht) |
| De evenementen zijn langer dan 8 dagen niet gelezen | De container leest eens per week en wacht na een start een week. Na een herstart verdwijnt de waarschuwing na de eerste lezing; anders zoals bij de vakanties, met `docker compose logs integratie-uitdordrecht` |
| De laatste lezing van de site is mislukt (reden) | Dezelfde redenen als bij de vakanties, plus `site_leeg` (een lezing zonder evenementen gaat niet door) en `veiligheidsgrens` (de lezing zou meer dan de helft van de bekende activiteiten laten verdwijnen; er is niets veranderd). Zie [Integratiecontainers](integratiecontainers.md#de-site-dajaksnl-lezen-kant-van-de-planner) |
| De site is langer dan 3 uur niet gelezen | De container leest elk uur (`LEES_INTERVAL` 60) en de grens is 3 keer dat interval. Kijk met `docker compose logs integratie-wordpress` of hij draait en of zijn token geldt. Stel je `LEES_INTERVAL` anders in, dan blijft de grens van 3 uur staan: de planner kent het interval niet |
| N opdrachten voor een concept zijn al langer dan 10 minuten open | De container pakt de opdracht niet op: hij draait niet, kan de planner niet bereiken of zijn token is verlopen of mist het recht `concepten:verwerken`. Kijk met `docker compose logs integratie-wordpress`. Een opdracht telt vanaf het moment dat ze open ging, ook als ze opnieuw is geopend |
| N opdrachten voor een concept zijn mislukt, of zijn onzeker | Zie **Klaar voor de site**: de reden staat bij de opdracht. Open haar opnieuw als de oorzaak weg is. Bij `onzeker` kan het concept al in WordPress staan; kijk er eerst, het kenmerk is de slug `planner-<kenmerk>` |
| N activiteiten staan al langer dan 30 dagen op concept | Kijk in WordPress of het concept nog nodig is en publiceer het, of zet de activiteit op haar pagina met **Zet terug op klaar** (zie Klaar voor de site). De termijn loopt vanaf het moment dat de activiteit op concept kwam; terugzetten en opnieuw klaarzetten start hem opnieuw |
| Migratieversie wijkt af (fout) | De database loopt voor of achter op de applicatie. Loopt ze achter, draai dan de container `migrate` opnieuw; loopt ze voor, start dan het image dat bij de database hoort |

De pagina toont geen omgevingswaarden, behalve de stand van `CONCEPTEN_INGESCHAKELD`, en nooit een wachtwoord, token of sleutel. Is de database niet bereikbaar, of mag `web` de tabellen niet lezen, dan meldt de pagina dat de database niet bereikbaar is en geeft `/status.json` 503. De foutklasse staat dan in het containerlog van `web`.

## Containerlog en toegangslog

Elke dienst schrijft naar stdout: `docker compose logs <dienst>`. `web` schrijft per verzoek één toegangsregel, met adres, tijd, methode, pad, status en bytes:

```
192.168.128.3 [24/Dec/2026:19:00:00 +0100] "GET /inloggen" 200 2866
```

Het pad staat er zonder querystring, dus zonder zoektermen, en wat na `/uitnodiging/` of `/herstel/` komt is vervangen door `...`. Een pad met procentcodering staat er tot het eerste `%`. De foutlog van Gunicorn krijgt hetzelfde masker. De healthcheck van Docker zelf staat er niet in. Het adres is dat van de bezoeker zoals Traefik het ziet (`PROXY_HOPS=1`). Een `X-Forwarded-For` die de bezoeker zelf meestuurt, telt niet: Traefik overschrijft hem. Het toegangslog is ook aan in `compose.dev.yml`.

Een weigering door Traefik, zoals een 429 van de rem op inloggen of een 413 boven 1 MB, komt in geen enkele log. De routers van de planner schrijven niets in de toegangslog van Traefik.

De toegangsregels bevatten IP-adressen. Bewaar de logs daarom niet langer dan nodig, en stem de bewaartermijn van logs en back-ups af op de termijn van 5 jaar voor de gegevens in de planner.

## Proberen

1. Start de stack en maak de accounts met `flask gebruiker seed` (zie `lokaal-starten.md`).
2. Log in als Bram (beheerder), open **Status** en controleer dat er geen waarschuwingen zijn.
3. Stop de worker met `docker compose -f compose.dev.yml stop worker` en wacht drie minuten. Vernieuw de pagina: de waarschuwing over de hartslag staat er.
4. Start hem met `docker compose -f compose.dev.yml start worker`; na een minuut is de waarschuwing weg.
5. Log in als Wies of Kees: `/log` en `/status` geven de melding dat je geen rechten hebt.

Elke handeling op het scherm Accounts (`/gebruikers`) staat daarna in het technische log; zie "Accounts beheren" in `documentatie/gebruikers/handleiding.md`.
