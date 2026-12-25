# ADR-016 Planregels en activiteiten

**Status:** Vastgesteld, 2026-12-24
**Datum:** 2026-12-23
**Versie:** v1.11.0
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

**Vaste activiteit.** Een vaste activiteit heeft naam, commissie, soort, vorm, tijden, beschrijving, niveau, standaardkeuzes voor WordPress en de keuze of vakanties en lange weekenden worden overgeslagen. De soort komt uit een vaste lijst in code (`open_dag`, `cursus_beginners`, `cursus_gevorderden`, `training` (de zwembadtraining), `techniektraining`, `thema_avond`, `overig`); de waarschuwingen gebruiken hem.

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

Een idee gaat nooit rechtstreeks naar WordPress. Klaar kan terug naar idee. Een concept zet een beheerder na 30 dagen met de hand terug op klaar (ADR-012). Concept en op de site zijn in de planner alleen te lezen; WordPress is leidend. Een activiteit met status klaar is ook alleen te lezen: wie haar wil wijzigen, zet haar eerst terug naar idee. Een bewerker kan een eigen activiteit (niet van een vaste activiteit) met status idee verwijderen; een idee van een vaste activiteit verdwijnt alleen via **Dit jaar niet**. Besluiten van de stakeholder, 2026-12-24.

**18 maanden vooruit.** De taak `ideeen` (ADR-007) maakt voor elke vaste activiteit een idee voor elke datum tussen vandaag en 18 maanden vooruit, als dat idee er nog niet is. Een unieke sleutel op vaste activiteit, jaar en volgnummer voorkomt dubbele ideeën. Wijzigt een vaste activiteit, dan rekent de planner haar ideeën vanaf vandaag opnieuw uit, behalve ideeën die een bewerker met de hand wijzigde en alles vanaf klaar. Elke wijziging met de hand beschermt het idee, niet alleen een andere datum (besluit van de stakeholder, 2026-12-24). Ideeën in het verleden blijven zoals ze waren.

**Andere datum.** Wie een idee niet wil op deze datum, krijgt drie voorstellen met een reden erbij, zoals "zelfde weekdag, een week later, geen botsing". Kandidaten liggen tot zes weken voor of na de oude datum. Ze vallen niet in een vakantie of lang weekend en geven geen waarschuwing. Volgorde: eerst dezelfde weekdag, dan de kleinste afstand, bij gelijke afstand de latere datum. Bij een cursus of training gaan de voorstellen over de begindatum en gelden de voorwaarden voor alle vier lessen. Een eigen datum kiezen kan ook; de waarschuwingen verschijnen dan wel. Hangt een andere activiteit met de vorm `relatief` van deze datum af, dan vraagt het formulier of haar ideeën mee schuiven.

**Dit jaar niet.** Het idee verdwijnt uit de kalender en blijft grijs in de lijst met mogelijkheden, met wie dat koos, wanneer en een eventuele reden. Het volgende jaar komt er weer een idee. **Toch plannen** zet het terug als idee, met de oude datum als die nog vrij is en anders het eerste voorstel.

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

**Eenmalige import.** De bestaande planning komt over met `flask planning importeren <bestand>`, op de server, één keer. Het bestand is JSON in de vorm van de planning uit de voorbereiding. Alleen records met status idee worden activiteiten; de rest telt als overgeslagen. Wat al op de site staat, komt binnen via het lezen van WordPress. Daarom draait de import na de eerste geslaagde lezing, zodat categorieën, locaties en organisatoren op naam te koppelen zijn; een onbekende naam blijft leeg. Een tweede import weigert de CLI. De uitkomst is één logregel `planning.geimporteerd` met aantallen, zonder inhoud. Het bestand komt nooit in de repository. Vaste activiteiten uit de voorbereiding voert een bewerker met de hand in; een tweede import komt er niet.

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
