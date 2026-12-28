# ADR-002 Frontend

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.4.0
**Bron:** afgeleid van botenloodsbeheer ADR-002 v1.2.7; besluiten van de stakeholder van 2026-12-23

## Context

De planner heeft een kalender, een lijst met mogelijkheden, een dashboard, formulieren voor activiteiten en vaste gegevens, en beheerschermen. Gebruikers zijn vrijwilligers, vaak op een telefoon. Bij het invullen van een datum willen ze direct zien of die botst met een vakantie of een andere activiteit. De stakeholder besloot: schermen en regels op de server, met alleen een klein script voor directe waarschuwingen.

## Besluit

De schermen zijn server-rendered met Jinja en gewone HTML-formulieren, zonder JavaScript-framework en zonder build-stap.

- **Huisstijl.** De Dajaks-basis met tokens en componenten, zoals in botenloodsbeheer. Lettertypen staan als woff2 onder `/static`. Alleen een licht thema.
- **Status.** Elke activiteit toont haar status als tekst en als kleur (ADR-016): idee oranje, klaar en concept groen, op de site blauw. De tekst staat er altijd bij, zodat kleur niet de enige drager is. In het raster van de kalender toont een activiteit geen statuskleur: klaar, concept en op de site zijn één blauw vlak, het idee een gestippelde rand; het verschil staat in de lijst (variant F, besluit van de stakeholder, 2026-12-27, #84).
- **Responsive.** Mobile first met grid en flexbox. De kalender toont op elk scherm elke maand als raster van zeven kolommen (ma tot en met zo) met daaronder een lijst van die maand, met alle 18 maanden op één pagina en links naar elke maand; op een telefoon staat één maand per rij. Een dag in het raster is geen link; activiteiten zijn links in de lijst. Wekelijkse tochten en lange weekenden staan alleen in het raster, voor een schermlezer als verborgen tekst per dag (besluit van de stakeholder, 2026-12-26); tabellen worden onder 40rem kaarten. Het raster gebruikt vlakken: activiteit blauw, schoolvakantie geel, wekelijkse tocht lichtblauw, tocht in een vakantie half geel en half lichtblauw; een activiteit in een vakantie heeft een gele hoek linksboven, op een tochtdag een lichtblauwe hoek rechtsonder; geel en lichtblauw zijn eigen waarden van de planner (`--pl-`) en halen tegen wit geen 3:1, dus de informatie staat ook als tekst (#84).
- **Formulieren.** Elk formulier heeft een CSRF-token en volgt post/redirect/get. De server berekent na het verzenden de waarschuwingen en toont ze bij het veld; ze houden niets tegen.
- **Script.** Twee bestanden: `passkey.js` voor WebAuthn (ADR-001) en `waarschuwing.js`. Dat laatste vraagt na een wijziging van soort, variant, datum, einddatum of tijd `GET /activiteiten/waarschuwingen` op met die velden als querystring, en bij een bestaande activiteit haar `id`, zodat ze niet tegen haar oude plaats waarschuwt (M3-08, #95). Een fout of een omleiding (verlopen sessie) laat de tekst staan en toont de tekst in een veld met `role="status"`. Dezelfde functie uit `planregels` (ADR-016) levert de waarschuwingen voor het script en na het verzenden. Zonder script werkt alles; de waarschuwingen verschijnen dan na het verzenden.
- **Toegankelijkheid.** Semantische HTML, een label bij elk veld, contrast volgens de basis.
- **CSP.** Traefik stuurt een strikte CSP met `script-src 'self'` (ADR-013). Er zijn geen inline scripts of styles.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| SPA met React of Vue | Tweede codebasis en build-keten; de API zou voor elk scherm moeten schrijven |
| htmx | Extra afhankelijkheid voor één veld met waarschuwingen; per scherm later toe te voegen |
| Waarschuwingen alleen na verzenden | De stakeholder wil ze direct in het formulier zien |
| Planregels in JavaScript | Twee implementaties die uit elkaar lopen |

## Gevolgen

- De waarschuwingsroute leest alleen. De querystring komt niet in de toegangslog (ADR-013). De route staat open voor bewerkers en beheerders (ADR-015).
- Kalender en dashboard laden als volledige pagina. Bij een paar honderd activiteiten per jaar is dat snel genoeg.
- Schermtests draaien met Playwright, ook zonder script voor de reservevorm.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.2.0 | 2026-12-24 | Kalender op elk scherm een lijst per week (besluit stakeholder 2026-12-24, #35) |
| v1.3.0 | 2026-12-26 | Kalender als maandraster met een lijst per maand; vervangt de lijst per week (besluit stakeholder 2026-12-26, #82) |
| v1.3.1 | 2026-12-27 | Kleuren van het maandraster volgens variant E: vlakken in plaats van strepen (besluit stakeholder 2026-12-27, #84) |
| v1.4.0 | 2026-12-28 | Script: ook variant, einddatum en `id` in de querystring; een fout of omleiding laat de tekst staan (aanvulling bij de bouw van M3-08, #95) |
| v1.3.2 | 2026-12-27 | Variant F in plaats van E: een activiteit krijgt een gele hoek in een vakantie en een lichtblauwe hoek op een tochtdag (besluit stakeholder 2026-12-27, #84) |
