# ADR-017 Externe kalenderbronnen

**Status:** Vastgesteld, 2026-12-24
**Datum:** 2026-12-23
**Versie:** v1.3.0
**Bron:** nieuw; besluiten van de stakeholder van 2026-12-23; aanroepen van de regie en foundation op 2026-12-23

## Context

De planner waarschuwt bij vakanties en evenementen in de stad (ADR-016). De stakeholder besloot op 2026-12-23 beide automatisch te lezen:

- schoolvakanties uit de open-data-API van de rijksoverheid, regio midden (CC-0);
- evenementen uit Uit Dordrecht, een commerciële site met The Events Calendar, dezelfde API als dajaks.nl;
- een aparte container per extern systeem, via de API van de planner zoals ADR-012.

Wat de aanroepen van 2026-12-23 lieten zien:

- `GET https://opendata.rijksoverheid.nl/v1/infotypes/schoolholidays/schoolyear/<jjjj-jjjj>?output=json` geeft `content[0].vacations[]` met `type`, `regions[]` (`region`, `startdate`, `enddate`). `type` en `schoolyear` hebben veel witruimte. Tijden zijn UTC: `2027-01-03T22:59:00.000Z` is het einde van 3 januari in Nederlandse tijd. Tot en met 2029-2030 geeft 200, latere jaren 404.
- Uit Dordrecht heeft 23 categorieën. `muziek` telt 253 evenementen, `festival` 3 en `festivals` 0. Grote evenementen kunnen ontbreken.
- De gebruiksvoorwaarden van Uit Dordrecht zijn onbekend. De stakeholder besloot daarna dat de planner live mag lezen, hooguit één keer per week.

## Besluit

**Containers.** Het image van `integratie-wordpress` (ADR-012) krijgt de instelling `BRON`. Het lezen van The Events Calendar bestaat daar al, en het lezen van de rijksoverheid is één JSON-aanroep. Elke bron is een eigen container met een eigen robottoken en alleen het eigen recht.

| Container | `BRON` | Leest | Token in | Recht |
|-----------|--------|-------|----------|-------|
| `integratie-wordpress` | `wordpress` | dajaks.nl (ADR-012) | `secrets/api_token` | `site:importeren`, `concepten:verwerken` |
| `integratie-rijksoverheid` | `rijksoverheid` | schoolvakanties | `secrets/api_token_rijksoverheid` | `vakanties:importeren` |
| `integratie-uitdordrecht` | `uitdordrecht` | evenementen, drie categorieën | `secrets/api_token_uitdordrecht` | `evenementen:importeren` |

Beide nieuwe containers staan op `koppeling` en `buiten` (ADR-013) en kennen geen WordPress-wachtwoord. `integratie-rijksoverheid` leest eens per dag (`LEES_INTERVAL` 1440 minuten). `integratie-uitdordrecht` leest eens per week (10080 minuten): een lagere waarde trekt de container op naar 10080, en na een start wacht hij eerst een volle week. Ze hebben de grenzen van ADR-012: geen omleidingen, time-out 20 seconden, hooguit 20 MB per antwoord, zonder root en alleen-lezen.

**Vakanties lezen.** De container begint bij het schooljaar waarin vandaag valt en vraagt elk volgend schooljaar op tot de eerste 404. Elk schooljaar dat de API levert, neemt hij helemaal over. Hij neemt elke vakantie met een regio `midden` of `heel Nederland`. Hij stript de witruimte, rekent `startdate` en `enddate` om naar Europe/Amsterdam en neemt daarvan de datum: `van` en `tot` tellen allebei mee. Elk schooljaar gaat als aparte aanroep naar de planner.

**Evenementen lezen.** De container leest zonder account `/wp-json/tribe/events/v1/events`, per categorie uit `BRON_CATEGORIEEN`, slugs gescheiden door komma's (standaard `festival,braderie-en-jaarmarkt,dorpsfeest`), van vandaag tot 18 maanden vooruit. Een evenement in twee categorieën stuurt hij één keer door. De lijst is instelbaar, zodat een beheerder zonder release een andere categorie kiest. Een evenement buiten die categorieën, zoals het Big Rivers Festival (categorie `muziek`, rond 250 evenementen en daarom bewust niet gelezen), komt binnen via `BRON_TITELS`: titels gescheiden door puntkomma's (een titel kan een komma bevatten), standaard `Big Rivers Festival`. De container zoekt per titel (`search=<titel>`, hetzelfde venster, dezelfde pagina's en grenzen) en neemt alleen een evenement mee waarvan de titel na `html.unescape`, samengevoegde spaties en zonder verschil in hoofdletters gelijk is aan de titel uit de instelling; "Big Rivers presents: …" blijft dus buiten. Een evenement dat ook via een categorie binnenkomt, gaat één keer door. Een lege `BRON_TITELS` betekent niet zoeken. De container maakt van elke titel uit de instelling enkele spaties (ook van een harde spatie of tab) en stopt bij het starten, met een vaste melding zonder de waarde, als een titel langer is dan 100 tekens of een stuurteken bevat (Unicode-categorie Cc of Cf). Een storing bij het zoeken is dezelfde `Mislukt` als bij een categorie. Wat nog ontbreekt, voegt een bewerker met de hand toe.

**Aanroepen naar de planner.** Het contract staat in `app/api/openapi.yaml`, net als in ADR-012.

| Aanroep | Recht | Argumenten | Terugkeerwaarde |
|---------|-------|------------|-----------------|
| `PUT /api/v1/bronnen/vakanties` | `vakanties:importeren` | `{"schooljaar": "2026-2027", "vakanties": [{"naam", "van", "tot"}]}`; datums als `JJJJ-MM-DD`, naam hooguit 100 tekens | 200 `{"ontvangen", "nieuw", "bijgewerkt", "overgeslagen", "ongeldig"}`; 413 boven 2 MB; 422 bij een ongeldige vorm of meer dan 100 vakanties |
| `PUT /api/v1/bronnen/evenementen` | `evenementen:importeren` | `{"evenementen": [{"bron_id", "naam", "van", "tot"}]}`; `bron_id` is het id op Uit Dordrecht | 200 met dezelfde aantallen; 413 boven 2 MB; 422 bij een ongeldige vorm of meer dan 1000 evenementen |
| `POST /api/v1/bronnen/<bron>/lezen-mislukt` | recht van de bron | `{"reden"}` uit de vaste lijst van ADR-012 | 201; andere reden of bron 422 |

**Schema.** `vakantie` en `evenement` krijgen `bron_sleutel` (uniek, leeg bij invoer met de hand) en `herkomst`:

| `herkomst` | Betekenis | Import |
|------------|-----------|--------|
| `hand` | Ingevoerd door een bewerker of beheerder | Raakt hem niet |
| `import` | Gelezen en niet aangepast | Werkt hem bij |
| `aangepast` | Gelezen en daarna gewijzigd in de planner | Slaat hem over |
| `verwijderd` | Gelezen en daarna verwijderd in de planner; de kalender toont hem niet | Slaat hem over |

De sleutel is bij vakanties schooljaar plus naam in kleine letters, bij evenementen `uitdordrecht:<bron_id>`. Een bewerker die een gelezen rij wijzigt of verwijdert, zet daarmee de herkomst; het planningslog toont het (ADR-006). Dit is de eenvoudigste veilige regel: een hand gaat altijd voor de import, en een verwijderde rij komt niet terug. Een evenement dat de import binnenhaalt, telt als zeker.

**Veiligheidsgrens.** De import voegt toe en werkt bij, maar verwijdert niets. Daarom is de grens van de helft uit ADR-012 hier niet nodig. Gegevens van buiten zijn externe invoer: de API valideert vorm, datums (`van` niet na `tot`) en lengte, slaat ongeldige rijen over en telt ze. Bij vakanties geldt ook een venster per schooljaar: `van` vanaf 1 juli van het eerste jaar en `tot` tot en met 30 september van het tweede jaar (de zomervakantie van `2026-2027` begint in juli 2027); een vakantie daarbuiten telt als ongeldig, zonder aparte logactie. Namen zijn platte tekst en de sjablonen coderen ze bij het tonen. Wat een import verandert, staat als aantallen in `taakrun`, niet als logregel per rij.

**404 en storingen.**

| Situatie | Gedrag |
|----------|--------|
| 404 | Het einde: de container vraagt niet verder, geen storing. Kwam er nog geen schooljaar binnen, dan `site_leeg` |
| Geen vakantie voor midden in een schooljaar | `site_leeg`, dat jaar gaat niet door |
| Time-out, verbroken verbinding, 5xx | `site_onbereikbaar`; er verandert niets, de volgende dag opnieuw |
| 4xx anders dan 404 | `site_geweigerd` |
| Geen evenementen in de categorie | Geldige uitkomst, geen storing; er verandert niets |

**Uit Dordrecht live.** Op de server staat `BRON_URL` op `https://uitdordrecht.com` (besluit 2026-12-23). Tests lezen de testopstelling van ADR-012 met nepgegevens.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Eén container voor beide bronnen | Besluit: een container per extern systeem |
| Een eigen image per bron | Dubbele code voor het lezen van The Events Calendar |
| Lezen in de worker | De worker heeft een databaserol; een lek van buiten komt dan bij de database |
| Alle categorieën van Uit Dordrecht | Honderden muziekavonden die geen botsing zijn |
| Import overschrijft wijzigingen | Een bewerker verliest zijn correctie bij de volgende lezing |

## Gevolgen

- Twee tokens en twee secrets meer op de server.
- Een vakantie die de rijksoverheid later intrekt, blijft in de planner; een bewerker verwijdert haar.
- De waarschuwing "vakanties bekend tot" (ADR-010) zegt nu dat de rijksoverheid nog niet verder heeft gepubliceerd.
- Na een herstart van `integratie-uitdordrecht` duurt het een week tot nieuwe evenementen binnenkomen.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Uit Dordrecht live, hooguit eens per week, drie categorieën in `BRON_CATEGORIEEN`; elk beschikbaar schooljaar, 404 is het einde (besluiten 2026-12-23); open vragen 1 en 2 beantwoord |
| v1.2.0 | 2026-12-24 | Vastgesteld door de stakeholder voor milestone 2 |
| v1.2.1 | 2026-12-30 | Venster per schooljaar bij de import van vakanties (#118, restrisico AEG-05); aanvulling binnen het besluit, overlay §4 |
| v1.3.0 | 2026-12-30 | Evenementen ook op titel lezen met `BRON_TITELS`, exacte titel na normalisatie, grens van 100 tekens en stop bij stuurtekens (#175, besluit stakeholder 2026-12-30) |
