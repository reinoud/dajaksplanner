# ADR-016 Planregels en activiteiten

**Status:** Vastgesteld, 2026-12-24
**Datum:** 2026-12-23
**Versie:** v1.20.0
**Bron:** nieuw; functioneel ontwerp van de planner, planregels uit de voorbereiding, besluiten van de stakeholder van 2026-12-23

## Context

De planner stelt elk jaar de vaste activiteiten voor, waarschuwt bij botsingen en helpt een andere datum te kiezen. In de voorbereiding zijn die regels geschreven als zuivere Python-functies met tests. Daar stonden de data in de code: jaren, vakanties en evenementen. De stakeholder wil vaste activiteiten, vakanties, feestdagen en evenementen in de planner zelf kunnen aanpassen. De repository is openbaar, dus de planning van de vereniging hoort er niet in.

## Besluit

**Een laag zonder database of web.** De regels staan in `app/planregels/`, alleen met de standaardbibliotheek. Ze krijgen gegevens als bevroren dataclasses en geven datums, waarschuwingen en voorstellen terug. `web` en `worker` zetten databaserijen om. Een test faalt als `planregels` Flask, SQLAlchemy of een andere module van de applicatie importeert. De tests uit de voorbereiding (geen botsingen, niet in vakanties) gaan mee, met verzonnen gegevens.

**Code en gegevens.** De code bevat alleen regels. Alles wat per jaar verschilt, staat in de database en is aan te passen door een bewerker of beheerder, met een logregel (ADR-006).

| Gegeven | Herkomst | In de kalender |
|---------|----------|----------------|
| Feestdagen | De worker berekent ze per jaar (Nieuwjaarsdag, Goede Vrijdag, eerste en tweede paasdag, Koningsdag, Bevrijdingsdag, Hemelvaart, eerste en tweede pinksterdag, eerste en tweede kerstdag) en slaat ze op; daarna aanpasbaar | ja |
| Lange weekenden | Afgeleid van de feestdagen: Pasen (vrijdag tot en met maandag), Hemelvaart (donderdag tot en met zondag), Pinksteren (zaterdag tot en met maandag) en Koningsdag (de dag zelf, met het weekend erbij als hij op vrijdag, zaterdag of maandag valt) | ja |
| Vakanties | Gelezen bij de rijksoverheid, regio midden (ADR-017), of ingevoerd: naam, van, tot | ja |
| Evenementen in de stad | Gelezen bij Uit Dordrecht, drie categorieën (ADR-017), of ingevoerd: naam, van, tot, zeker of geschat | nee, alleen voor waarschuwingen |
| Wekelijkse tochten | Ingesteld door een beheerder: weekdag, begin- en eindtijd, naam, periode `hele_jaar` of `zomertijd` | ja, als vaste achtergrondregel |

Een wekelijkse tocht is geen activiteit: geen idee, geen status en niets naar WordPress. Op dajaks.nl staat elke tocht als evenement met alleen de categorie `clubtochten`; ADR-012 beschrijft hoe het lezen dat behandelt. De periode `zomertijd` volgt de zomertijd van Europe/Amsterdam, berekend met `zoneinfo`.

**Vaste activiteit.** Een vaste activiteit heeft naam, commissie, soort, vorm, tijden, beschrijving, niveau, standaardkeuzes voor WordPress en de keuze of vakanties en lange weekenden worden overgeslagen. De soort komt uit een vaste lijst in code (`open_dag`, `cursus_beginners`, `cursus_gevorderden`, `training` (de zwembadtraining), `techniektraining`, `thema_avond`, `overig`); de waarschuwingen gebruiken hem. Het niveau is een getal van 0 tot 3, gekozen uit een keuzelijst in het formulier; op de site wordt het een aantal kano-tekens (ADR-012). De migratie zet bestaande tekst die een cijfer van 0 tot 3 is om naar dat getal. Andere tekst wordt 0 en komt als regel `Niveau: <oude tekst>` achter de beschrijving, zodat er niets verloren gaat; de bewerker ruimt die regel zelf op. Past dat niet in de 2000 tekens van de beschrijving, dan stopt de migratie en noemt ze het aantal rijen; de uitrol (M4-11) gaat dat vooraf na op de server. De migratie meldt hoeveel rijen zo zijn omgezet. Besluit van de stakeholder, 2026-12-30 (F1). De standaardkeuzes voor WordPress zijn categorieën, tags, locatie en organisator, als `wp_id` uit de keuzelijsten van de site (ADR-012). Een nieuw idee neemt ze over; de bewerker wijzigt ze per activiteit tot die klaar is. Besluiten van de stakeholder, 2026-12-30 (V2, V3, V4).

**Keuzes bewaren** (ontwerppunt voor M4-04, binnen V3 en V4). Een activiteit en een vaste activiteit bewaren categorieën en tags als lijst van `wp_id`, en locatie en organisator elk als één `wp_id`. Er is geen verwijzende sleutel naar de tabel `keuze`, want elke lezing vervangt de keuzelijsten (ADR-012). Verdwijnt een keuze van de site, dan blijft het `wp_id` staan en toont het formulier "niet meer op de site". De bewerker wijzigt de keuzes zolang de activiteit idee is. Bij een activiteit van de site (met `wp_id`) neemt de lezing de keuzes over van de site.

| Vorm | Betekenis | Voorbeeld |
|------|-----------|-----------|
| `maanddag` | De n-de weekdag van een maand, ook de laatste | Derde dinsdag van maart |
| `relatief` | Een aantal dagen voor of na een andere vaste activiteit, of voor of na het begin van de zomertijd of de wintertijd, eventueel naar de eerstvolgende weekdag op of na de berekende dag, ook bij een aantal dagen ervoor | Cursus begint op de woensdag na de open dag; de zaterdag vóór het begin van de zomertijd (verschil -1) |
| `reeks` | Een aantal keer dezelfde weekdag vanaf een begin, met een stap in weken | Vier zondagen vanaf de laatste zondag van januari |
| `datum` | Een eigen datum per jaar; zonder datum geen idee | Een meerdaagse tocht |

Slaat een activiteit vakanties en lange weekenden over en valt de datum daarin, dan schuift ze per week op tot een vrije dag. Bij een reeks geldt dat per datum. Een eigen datum (vorm `datum`) schuift nooit: die is een bewuste keuze, en W6 waarschuwt als hij in een vakantie of lang weekend valt.

Een vaste activiteit duurt een aantal dagen, standaard 1; de vorm geeft de eerste dag. Een meerdaagse activiteit, zoals een kampeerweekend, heeft daardoor een begin- en een einddatum. De vorm `relatief` rekent vanaf de berekende datum van de andere vaste activiteit, niet vanaf de datum die haar idee nu heeft. Een `relatief` heeft precies één basis: een andere vaste activiteit, of het begin van de zomertijd (laatste zondag van maart) of de wintertijd (laatste zondag van oktober) in Europe/Amsterdam, berekend met `zoneinfo`. De zaterdag vóór de tijdwissel is niet altijd de laatste zaterdag van de maand, zoals in 2029 (24 en 31 maart). Besluit van de stakeholder, 2026-12-25 (#72). Een bewerker kan een vaste activiteit verwijderen. Haar ideeën vanaf vandaag die nog idee zijn en geen eigen datum kregen, gaan mee; activiteiten vanaf klaar en eerdere ideeën blijven, zonder koppeling. Hangt een andere vaste activiteit met de vorm `relatief` van haar af, dan kan ze niet weg. Een idee dat een bewerker met de hand wijzigde, dat klaar is of in het verleden ligt, houdt zijn plaats in de reeks: verschuift de regel, dan komt er geen tweede idee naast. Besluiten van de stakeholder, 2026-12-24.

**Cursus en training.** Een cursus (`cursus_beginners` of `cursus_gevorderden`) is vier lessen op vier opvolgende weken, in de variant `zaterdag` (09:00 tot 12:00) of `woensdag` (18:30 tot 21:30). Een `training` (de zwembadtraining) is vier opvolgende zaterdagen met een eigen tijd. De `techniektraining` is een gewone activiteit en valt niet onder deze regel. De bewerker kiest soort, variant en begindatum; de planner rekent de andere lessen uit. Levert een vorm een andere weekdag op, dan schuift de begindatum naar de eerstvolgende dag van de variant. Een cursus of training is één activiteit en geen reeks: in de kalender staat elke les, en elke les opent dezelfde activiteit. De standaardcategorie op WordPress is `opleidingen`. Een cursus of training schuift nooit; overslaan geldt niet voor deze soorten. Valt een les in een vakantie of lang weekend, dan blijven de data staan en geeft W6 een waarschuwing.

**Statussen.**

| Status | Betekenis | Kleur | Wie zet hem |
|--------|-----------|-------|-------------|
| idee | Voorgesteld door de planner of bedacht door een bewerker | oranje | worker, bewerker |
| klaar | Datum, tijd en tekst nagekeken | groen | bewerker |
| concept | Naar WordPress gestuurd (ADR-012) | groen | beheerder |
| op de site | Gepubliceerd, gevonden bij het lezen; bij een cursus of training alle vier lessen | blauw | integratiecontainer |

Een activiteit die alleen op de site staat, krijgt bij het lezen status op de site, soort `overig` en een lege commissie; de planner toont haar als "van de site" en ze telt mee in de waarschuwingen (besluit van de stakeholder, 2026-12-30, V5). Een idee gaat nooit rechtstreeks naar WordPress. Klaar kan terug naar idee. Een concept zet een beheerder na 30 dagen met de hand terug op klaar (ADR-012). Concept en op de site zijn in de planner alleen te lezen; WordPress is leidend. Een activiteit met status klaar is ook alleen te lezen: wie haar wil wijzigen, zet haar eerst terug naar idee. Een bewerker kan een eigen activiteit (niet van een vaste activiteit) met status idee verwijderen; een idee van een vaste activiteit verdwijnt alleen via **Dit jaar niet**. Besluiten van de stakeholder, 2026-12-24.

**18 maanden vooruit.** De taak `ideeen` (ADR-007) maakt voor elke vaste activiteit een idee voor elke datum tussen vandaag en 18 maanden vooruit, als dat idee er nog niet is. Een unieke sleutel op vaste activiteit, jaar en volgnummer voorkomt dubbele ideeën. Wijzigt een vaste activiteit, dan rekent de planner haar ideeën vanaf vandaag opnieuw uit, behalve ideeën die een bewerker met de hand wijzigde en alles vanaf klaar. Elke wijziging met de hand beschermt het idee, niet alleen een andere datum (besluit van de stakeholder, 2026-12-24). Ideeën in het verleden blijven zoals ze waren.

**Herrekenen na een vakantie.** Een nieuwe, gewijzigde of verwijderde vakantie verschuift ideeën met overslaan via `herreken`: voor elke vaste activiteit met overslaan en wat er via `relatief` van afhangt, met dezelfde grenzen als hierboven (ontwerppunt M3-04, #46). Wijzigt een bewerker of beheerder een vakantie, dan herrekent `web` direct, in dezelfde transactie. Na een import via de API (ADR-017) herrekent de taak `ideeen` bij haar volgende dagelijkse run, na het aanvullen. Zo heeft `planner_api` geen recht op `activiteit` nodig; tot die run toont W6 de botsing. De taak verwijdert geen idee: valt een idee door het schuiven buiten het venster, dan blijft het staan. De taak wijzigt alleen `datum` en `einddatum`; de andere kolommen houdt `web` bij het opslaan van de vaste activiteit bij. Migratie 0017 geeft `planner_taken` daarom UPDATE op alleen die twee kolommen van `activiteit`; zo volgen de rechten in de database ADR-007 ("activiteit lezen, aanmaken en bijwerken"), zonder recht om te verwijderen.

**Eén slot voor ideeën.** Elke transactie in `web` die een vaste activiteit, een vakantie of een idee van een vaste activiteit wijzigt, neemt eerst `pg_advisory_xact_lock(2)`, de sleutel van de taak `ideeen`, en leest pas daarna. Na 10 seconden wachten (`SET LOCAL lock_timeout`) volgt 409. Zo lopen `web` en de taak na elkaar, en overschrijft de taak geen idee dat een bewerker net wijzigde. Voor de races uit #47 betekent dat:

- X verwijderen terwijl Y op `relatief` naar X gaat: de tweede transactie ziet de eerste en meldt dat X weg is of nog nodig is (422);
- de taak zet een net verwijderd idee terug: de taak leest pas na de wijziging, of `web` ruimt na de taak op;
- X opslaan terwijl een bewerker Y verwijdert: `herreken` laadt Y pas na de verwijdering, of Y gaat pas daarna weg.

Als vangnet geven `IntegrityError` en `StaleDataError` op deze routes 409 met de vraag opnieuw op te slaan, nooit 500. Elke race krijgt een test.

**Andere datum.** Wie een idee niet wil op deze datum, krijgt drie voorstellen met een reden erbij, zoals "zelfde weekdag, een week later, geen botsing". Kandidaten liggen tot zes weken voor of na de oude datum, en niet vóór vandaag. Ze vallen niet in een vakantie of lang weekend en geven geen waarschuwing. Volgorde: eerst dezelfde weekdag, dan de kleinste afstand, bij gelijke afstand de latere datum. Bij een cursus of training gaan de voorstellen over de begindatum en gelden de voorwaarden voor alle vier lessen. Een eigen datum kiezen kan ook; de waarschuwingen verschijnen dan wel.

**Meeschuiven bij `relatief`.** Krijgt het idee van vaste activiteit X een andere datum, via **Andere datum** of in het formulier, en hangt een vaste activiteit met de vorm `relatief` van X af, dan vraagt het formulier of haar ideeën meeschuiven. Het toont een vinkje, standaard uit, met de ideeën die zouden schuiven en hun nieuwe datum. In het formulier is dat een bevestigingsstap: het eerste **Opslaan** met een nieuwe datum slaat niets op en toont de lijst, het tweede slaat op. Besluit van de stakeholder, 2026-12-28 (V5). De regel `relatief` zelf blijft rekenen vanaf de berekende datum.

| Vraag | Keuze |
|-------|-------|
| Wanneer | Alleen bij het idee van X met volgnummer 1, want `relatief` rekent vanaf de eerste datum |
| Welke ideeën | Van elke vaste activiteit die direct of via een keten van `relatief` van X afhangt, met hetzelfde `jaar` als het idee van X; alleen status idee, niet beschermd, niet **dit jaar niet** en met een datum vanaf vandaag |
| Hoeveel | Evenveel dagen als het idee van X, ook verder in de keten. Bij een cursus of training schuift de begindatum daarna naar de eerstvolgende dag van de variant |
| Daarna | Elk meegeschoven idee telt als wijziging met de hand: beschermd en met W6 |
| Log | Per meegeschoven idee `activiteit.meegeschoven` in het planningslog, met verwijzingen naar dat idee en naar het idee van X en de oude en nieuwe datum, in dezelfde transactie |

Een beschermd idee schuift niet mee: dat was al een bewuste keuze. Is het vinkje uit, dan blijft alles staan.

**Dit jaar niet.** Het idee verdwijnt uit de kalender en blijft grijs in de lijst met mogelijkheden (`/mogelijkheden`, elke rol: alle ideeën van vandaag tot 18 maanden vooruit), met wie dat koos, wanneer en een eventuele reden. Het volgende jaar komt er weer een idee. **Toch plannen** zet het terug als idee, met de oude datum als die nog vrij is en anders het eerste voorstel.

Wie, wanneer en reden staan in drie kolommen van `activiteit`: `niet_dit_jaar_op` (tijdstip), `niet_dit_jaar_door` (verwijzing naar het account, `ON DELETE SET NULL`) en `niet_dit_jaar_reden` (hooguit 200 tekens, mag leeg). Het idee houdt status idee; een gevulde `niet_dit_jaar_op` haalt het uit de kalender en van het dashboard. Bij herrekenen en meeschuiven telt het als beschermd, en zijn sleutel blijft bezet, zodat de taak `ideeen` er geen tweede idee naast zet. **Toch plannen** maakt de drie kolommen leeg. Beide handelingen schrijven een logregel in het planningslog: `activiteit.dit_jaar_niet` met de reden en `activiteit.toch_gepland`. Het log houdt de geschiedenis bij, de kolommen de stand van nu (ontwerppunt M3-07, #94).

Kolommen en geen logregel als bron, omdat de lijst de stand van nu toont, ook aan een kijker, die geen log ziet (ADR-006). De lijst toont de naam via het account; na het verwijderen van het account staat er "verwijderd account". De opschoning (ADR-006, stap 2) maakt `niet_dit_jaar_door` en `niet_dit_jaar_reden` leeg bij een activiteit waarvan de einddatum meer dan 5 jaar geleden ligt. De naam blijft dus hooguit 5 jaar na de activiteit bewaard, net als in het log.

**Waarschuwingen.** Ze houden niemand tegen en verschijnen in het formulier, in de kalender en op het dashboard. De lijst staat in code:

| # | Waarschuwing |
|---|--------------|
| W1 | Open dag tijdens een evenement in de stad, een vakantie of een lang weekend |
| W2 | Gevorderdencursus in dezelfde week als een training of techniektraining; een beginnerscursus mag wel |
| W3 | Cursus op de dag van de open dag |
| W4 | Elke activiteit in de week van Kerst: 24 december tot en met 1 januari |
| W5 | Techniektraining op vrijdag, de avond van de clubavonden |
| W6 | Datum in een vakantie of lang weekend, behalve bij een idee van een vaste activiteit die vakanties en lange weekenden bewust niet overslaat; dus ook bij een eigen datum, een eigen activiteit en een les van een cursus of training |
| W7 | Vakanties nog niet bekend voor deze datum |
| W8 | Activiteit op een dag en tijd van een wekelijkse tocht; een activiteit van een hele dag telt op elk tijdstip |

Bij een cursus of training toetst de planner elke waarschuwing per les. W4 en W6 zijn besluiten van de stakeholder van 2026-12-24. Verder geldt: een week is maandag tot en met zondag; W1 geldt ook voor een geschat evenement, met "geschat" in de tekst; W2 en W3 vergelijken met alle andere activiteiten, in elke status; een meerdaagse activiteit telt voor W8 als hele dag op elke dag; W7 geldt na de einddatum van de laatst bekende vakantie. Rijen met herkomst `verwijderd` tellen nergens mee. De uitzondering op W6 geldt ook voor zo'n activiteit met status klaar. Een wijziging met de hand, ook alleen van de naam, telt als eigen datum en geeft dus W6 (besluit van de stakeholder, 2026-12-24).

**Dashboard.** Het dashboard is de startpagina `/`. Die staat al achter de inlog en is open voor elke rol (`web.start`, ADR-015). Het dashboard leest alleen en laadt als volledige pagina (ADR-002). Besluit van de stakeholder, 2026-12-28 (V4).

| Blok | Inhoud |
|------|--------|
| Ideeën | Elke activiteit met status idee van vandaag tot en met 56 dagen vooruit, op datum, met een link |
| Waarschuwingen | Elke activiteit in elke status van vandaag tot 6 maanden vooruit met minstens één waarschuwing; per waarschuwing code en tekst, bij een cursus of training per les, uit dezelfde functie in `planregels` als het formulier |
| Aantallen | Per maand van de kalender (18 maanden vanaf de huidige maand) het aantal activiteiten per status, geteld in de maand van de begindatum |

Een idee met **dit jaar niet** telt nergens mee. Wekelijkse tochten staan er niet op. Elke rol volgt de links naar een activiteit; een kijker ziet geen knop om te wijzigen. Een vierde blok verschijnt als een cursus of training die nog niet voorbij is minstens één les met een `wp_id` heeft: **Cursussen en trainingen op de site**, per cursus "2 van 4 lessen op de site" (M4-08). Het blok staat er niet zonder zo'n cursus. De statuswaarschuwingen voor concepten staan op `/status` (ADR-010).

**Eenmalige import.** De bestaande planning komt over met `flask planning importeren <bestand>`, op de server, één keer. Het bestand is JSON in de vorm van de planning uit de voorbereiding. Alleen records met status idee worden activiteiten; de rest telt als overgeslagen. Wat al op de site staat, komt binnen via het lezen van WordPress. Daarom draait de import na de eerste geslaagde lezing, zodat categorieën, locaties en organisatoren op naam te koppelen zijn; een onbekende naam blijft leeg. Een tweede import weigert de CLI; dat steunt op de logregel, die na 5 jaar met de opschoning verdwijnt (ADR-006), een aanvaard restpunt omdat de import alleen bij de start nodig is. De uitkomst is één logregel `planning.geimporteerd` met aantallen, zonder inhoud. Het bestand komt nooit in de repository. Vaste activiteiten uit de voorbereiding voert een bewerker met de hand in; een tweede import komt er niet. Een geïmporteerd idee krijgt soort `overig` en een lege commissie, zoals een activiteit van de site (V5), en geen vaste activiteit; de bewerker vult commissie en soort aan (besluit stakeholder 2026-12-30, ontwerppunt binnen dit besluit).

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Gegevens in de code, zoals in de voorbereiding | Niet aan te passen in de planner, en de planning komt in een openbare repository |
| Regels in de database als formules | Moeilijk te testen; vier vormen dekken de lijst |
| Waarschuwingen die opslaan tegenhouden | Besluit: waarschuwingen houden niemand tegen |
| Aparte regel voor de keuze van de open dag | Eén speciale functie naast vier vormen; W1 en de voorstellen doen hetzelfde werk |
| Vaste activiteiten ook importeren | Besluit van de stakeholder: met de hand, een paar uur werk |

## Gevolgen

- De open dag volgt de vorm `maanddag` met overslaan. De regel uit de voorbereiding die de open dag zo kiest dat de cursus vóór de zomervakantie klaar is, vervalt; W1 en de voorstellen vangen dat op.
- Na de zomer van het laatste bekende jaar zijn de vakanties onbekend. W7 en de statuspagina (ADR-010) melden dat.
- Een cursus is in de planner één geheel en op de site vier evenementen; ADR-012 beschrijft de opdrachten per les.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Vakanties en evenementen uit ADR-017; wekelijkse tochten en W8; W4 voor elke activiteit en vaste activiteiten met de hand (besluiten 2026-12-23), open vragen vervallen |
| v1.2.0 | 2026-12-23 | Cursus en training als vier lessen die niet schuiven, W6 per les, voorstellen voor de begindatum, wekelijkse tochten op de site, drie categorieën van Uit Dordrecht (besluiten 2026-12-23); open vraag over W5 |
| v1.3.0 | 2026-12-23 | Soort `techniektraining` naast de zwembadtraining; W5 geldt voor de techniektraining (besluit 2026-12-23), open vraag 1 vervalt |
| v1.4.0 | 2026-12-24 | Vastgesteld door de stakeholder voor milestone 2 |
| v1.5.0 | 2026-12-24 | Feestdagen met Nieuwjaarsdag, lange weekenden per feestdag en `relatief` altijd vooruit (besluiten stakeholder 2026-12-24, #32) |
| v1.6.0 | 2026-12-24 | Duur in dagen, `relatief` vanaf de berekende datum, verwijderen van een vaste activiteit, herrekenen vanaf vandaag (besluiten stakeholder 2026-12-24, #34) |
| v1.7.0 | 2026-12-24 | Een eigen datum schuift niet en valt onder W6; een beschermd idee houdt zijn plaats (besluiten stakeholder 2026-12-24, #34) |
| v1.8.0 | 2026-12-24 | Elke wijziging met de hand beschermt een idee; klaar alleen te lezen; een eigen activiteit met status idee kan weg (besluiten stakeholder 2026-12-24, #35) |
| v1.10.0 | 2026-12-24 | W6: uitzondering ook bij status klaar; elke wijziging met de hand geeft W6 (besluit stakeholder 2026-12-24, #36) |
| v1.9.0 | 2026-12-24 | W4 van 24 december tot en met 1 januari, W6 voor elke activiteit behalve een vaste die niet overslaat (besluiten stakeholder 2026-12-24, #36); uitleg van week, geschat, W2, W3, W7 en W8 |
| v1.11.0 | 2026-12-25 | `relatief` ook vanaf het begin van de zomertijd of de wintertijd (besluit stakeholder 2026-12-25, #72) |
| v1.12.0 | 2026-12-28 | Meeschuiven bij `relatief` (V5) en het dashboard (V4), besluiten stakeholder 2026-12-28; ontwerppunten van foundation voor milestone 3: herrekenen na een vakantie en één slot voor ideeën (M3-04, #46, #47), kolommen voor **dit jaar niet** (M3-07, #94) |
| v1.14.0 | 2026-12-28 | Pad en venster van de lijst met mogelijkheden (aanvulling bij de bouw van M3-07, #94) |
| v1.13.0 | 2026-12-28 | Aanvulling bij de bouw van M3-06 (#93): een voorstel voor een andere datum ligt niet vóór vandaag; de voorvertoning van het meeschuiven in het formulier is een bevestigingsstap op de server (ADR-002); verduidelijking, geen nieuw besluit |
| v1.15.0 | 2026-12-28 | Aanvulling bij de bouw van M3-04 (#46): de taak `ideeen` wijzigt bij herrekenen alleen `datum` en `einddatum`; migratie 0017 geeft `planner_taken` UPDATE op die twee kolommen, zodat de rechten in de database ADR-007 volgen (besluit regie 2026-12-28) |
| v1.16.0 | 2026-12-30 | Niveau als getal van 0 tot 3 met migratie van de vrije tekst, standaardkeuzes voor WordPress als `wp_id` die een idee overneemt, activiteit alleen op de site met soort `overig` en lege commissie (besluiten stakeholder 2026-12-30, V2 tot en met V5, milestone 4) |
| v1.17.0 | 2026-12-30 | Niveautekst die geen cijfer van 0 tot 3 is, gaat achter de beschrijving in plaats van verloren (besluit stakeholder 2026-12-30, F1) |
| v1.18.0 | 2026-12-30 | Keuzes bewaren als `wp_id` zonder verwijzende sleutel naar `keuze`, "niet meer op de site" in het formulier, de lezing neemt de keuzes van een activiteit van de site over (ontwerppunt foundation voor M4-04, binnen V3 en V4) |
| v1.19.0 | 2026-12-30 | Eenmalige import: een geïmporteerd idee krijgt soort `overig` en een lege commissie, zonder vaste activiteit (besluit stakeholder 2026-12-30, ontwerppunt voor M4-05, #163) |
| v1.20.0 | 2026-12-31 | Dashboard: blok Cursussen en trainingen op de site, "2 van 4 lessen op de site" (M4-08, #166) |
