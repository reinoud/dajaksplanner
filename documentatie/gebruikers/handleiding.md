# Handleiding jaarplanner

Deze handleiding is voor beheerders, bewerkers en kijkers van de jaarplanner. Ze groeit mee met de applicatie: elk onderdeel komt erbij zodra het gebouwd is.

Wat de planner gaat doen, staat in de `README.md` in de root. Wat er nu werkt, staat hieronder.

## Planregels

De planner rekent datums uit volgens vaste regels. Je gebruikt ze bij het vastleggen van een vaste activiteit (zie hieronder).

## Vaste activiteiten

Bewerkers en beheerders zien bovenaan **Vaste activiteiten**. Een vaste activiteit komt elk jaar terug; de planner stelt haar voor als idee, tot 18 maanden vooruit. Kijkers lezen de ideeën in de kalender (zie Kalender en activiteiten).

**Toevoegen.** Vul het formulier in en kies **Toevoegen**. Je geeft een naam, de commissie, de soort, de vorm, het aantal dagen en eventueel begin- en eindtijd (beide leeg is een hele dag). Daarna kom je op het wijzigscherm, waar onder **Komende ideeën** de datums staan die de planner heeft uitgerekend.

**De vorm bepaalt de datum.** Vul alleen de velden in die bij de vorm horen; de rest negeert de planner.

| Vorm | Wat je invult | Voorbeeld |
|------|---------------|-----------|
| Maanddag | maand, weekdag en welke keer in de maand (ook de laatste) | de derde dinsdag van maart |
| Relatief | bij **Rekent vanaf** één basis: een andere vaste activiteit, **Begin zomertijd** of **Begin wintertijd**; dan het aantal dagen erna (of ervoor, met een min) en eventueel een weekdag | de woensdag na de open dag; de zaterdag vóór de zomertijd (basis Begin zomertijd, -1 dag) |
| Reeks | maand, weekdag en welke keer voor de eerste datum, het aantal keer en de stap in weken | vier zondagen vanaf de laatste zondag van januari |
| Eigen datum per jaar | één datum per regel (jjjj-mm-dd), hooguit één per jaar | een tochtweekend |

Bij een relatieve vorm rekent de planner vanaf de berekende datum van de andere vaste activiteit, ook als iemand het idee van die activiteit naar een andere dag verzette. Bij een reeks is dat de eerste datum van de reeks. Het begin van de zomertijd is de laatste zondag van maart, het begin van de wintertijd de laatste zondag van oktober (Europa/Amsterdam). Kies voor de zaterdag ervoor -1 dag: dat is niet altijd de laatste zaterdag van de maand, want in 2029 en 2035 is het 24 maart en niet 31 maart. Een activiteit met een tijdwissel als basis hangt van geen andere activiteit af, en andere activiteiten kunnen dus gewoon weg. Bij de vorm Eigen datum komt er in een jaar zonder datum geen idee.

**Meerdere dagen.** Vul bij Aantal dagen bijvoorbeeld 2 in voor een weekend. Het idee krijgt een begin- en een einddatum; de begintijd geldt op de eerste dag en de eindtijd op de laatste.

**Overslaan.** Met **Vakanties en lange weekenden overslaan** schuift de activiteit per week op als de datum in een vakantie of een lang weekend valt. Dat geldt niet voor een cursus, een training en de vorm Eigen datum.

**Cursus en training.** Een cursus (beginners of gevorderden) heeft de variant zaterdag of woensdag en krijgt de tijden van die variant. Een training is altijd op zaterdag, met eigen tijden. Beide duren één dag, hebben één idee per jaar en kennen geen reeks; de kalender toont de vier lessen (zie Kalender en activiteiten). Kies je in het formulier een cursus of training, dan selecteert de planner de categorie **Opleidingen** voor (als die in de lijst staat en je nog niets koos); je kunt hem weghalen.

**Voor WordPress.** Onder het formulier kies je de standaardkeuzes voor dajaks.nl: categorieën en tags (houd Ctrl of Cmd ingedrukt voor meer dan één), een locatie en een organisator. De lijsten komen van de site en zijn zo actueel als de laatste keer dat de planner de site las. Je kunt alleen kiezen wat in de lijst staat. Elk nieuw idee van deze vaste activiteit neemt de keuzes over; bestaande ideeën houden hun eigen keuzes (leeg als ze er geen kregen). Een keuze die van de site verdween, blijft staan met de tekst **Niet meer op de site**, tot je hem weghaalt.

**Opslaan.** Na het opslaan rekent de planner de ideeën van deze activiteit opnieuw uit, en die van activiteiten die er via Relatief van afhangen. Dat geldt alleen voor ideeën vanaf vandaag die nog idee zijn en geen eigen datum kregen. Een idee dat een bewerker met de hand wijzigde, een activiteit vanaf klaar en eerdere ideeën blijven zoals ze zijn. Een wijziging van een vakantie rekent de ideeën met overslaan zelf opnieuw uit (zie Vakanties, evenementen, feestdagen en tochten).

**Klopt iets niet?** Een ontbrekend of ongeldig veld, een kring (A rekent vanaf B en B vanaf A) of een tweede datum in hetzelfde jaar geeft een uitleg bij het veld; er wordt dan niets bewaard.

**Verwijderen.** Kies **Verwijderen** in de rij en bevestig met de knop met de naam erop. De toekomstige ideeën die nog idee zijn en die niemand met de hand wijzigde, gaan mee. Activiteiten vanaf klaar en eerdere ideeën blijven staan, zonder koppeling aan de vaste activiteit. Rekent een andere vaste activiteit met Relatief vanaf deze, dan weigert de planner het verwijderen en noemt ze die activiteit: wijzig of verwijder die eerst.

Elke wijziging staat met oud en nieuw in het log (`vaste_activiteit.*`); het aanvullen van ideeën staat als `idee.aangevuld` met aantallen.

## Dashboard

De startpagina (`/`, ook de naam **Dajaks jaarplanner** bovenaan) is het dashboard. Elke rol ziet het en kan er niets wijzigen; wel volg je de links naar een activiteit. Het heeft drie blokken, en een vierde zodra een cursus of training op de site staat.

- **Ideeën in de komende 8 weken.** Elk idee van vandaag tot en met 56 dagen vooruit, op datum.
- **Waarschuwingen in de komende 6 maanden.** Elke activiteit, in elke status, die in de periode van vandaag tot en met dezelfde dag een half jaar later valt en minstens één waarschuwing heeft, met de code (W1 tot en met W8) en de tekst. Een cursus of training staat per les. Een activiteit van meerdere dagen die eerder begon en nog loopt, telt mee en toont al haar waarschuwingen.
- **Aantallen per maand.** Per maand van de kalender (18 maanden vanaf deze maand) het aantal activiteiten per status, geteld in de maand van de begindatum. Kies een maand om naar de kalender te gaan.
- **Cursussen en trainingen op de site.** Alleen als er een is: elke cursus of training die nog niet voorbij is en waarvan minstens één les als concept of gepubliceerd bij dajaks.nl staat, met "2 van 4 lessen op de site" als twee lessen er staan.

Een idee dat dit jaar niet staat en een wekelijkse tocht tellen nergens mee. Is er niets te melden, dan staat er een zin in plaats van een lijst.

## Kalender en activiteiten

**Kalender.** Kies **Kalender** bovenaan. De pagina toont 18 maanden, vanaf de eerste van deze maand, als maandraster: elke maand een raster van zeven kolommen (maandag tot en met zondag) met daaronder een lijst van die maand. Op een telefoon staat één maand per rij. Bovenaan staan een legenda en links naar elke maand. In het raster zie je activiteiten (donkerblauw vlak met wit nummer, ongeacht de status; met een gele hoek linksboven in een vakantie en een lichtblauwe hoek rechtsonder op een dag met een wekelijkse tocht), schoolvakanties (geel vlak), wekelijkse tochten (lichtblauw vlak), een tocht in een vakantie (schuin half geel, half lichtblauw), ideeën (gestippelde rand om de dag), feestdagen (rood vet nummer; op een activiteit wit met een rode streep eronder), lange weekenden (dunne grijze rand binnen de dag) en vandaag (onderstreept nummer). Een dag met meer markeringen toont ze samen. De legenda bovenaan laat elke vorm zien. Een dag in het raster is geen knop; kies een activiteit in de lijst eronder. De lijst toont feestdagen, vakanties met begin en einde, activiteiten en hun waarschuwingen. Tochten en lange weekenden staan alleen in het raster; een schermlezer leest ze bij de dag mee. Evenementen staan er niet in. In de lijst toont elke activiteit haar status als tekst en als kleur: idee (oranje), klaar en concept (groen), op de site (blauw); in het raster zijn klaar, concept en op de site hetzelfde blauwe vlak. Een cursus of training staat als vier lessen, en elke les opent dezelfde activiteit.

**Activiteiten van de site.** Een activiteit die de planner op dajaks.nl vond en niet zelf kende, staat in de kalender met status op de site en bij **Commissie** de tekst "van de site". Ze telt mee voor de waarschuwingen. Staat ze niet meer op de site, dan blijft ze in de planner staan. Een wekelijkse tocht van de site (alleen de categorie clubtochten) staat niet in de kalender, het dashboard en de waarschuwingen.

**Een activiteit lezen.** Kies de naam in de kalender. Iedereen met een account leest de activiteit; alleen bewerkers en beheerders wijzigen.

**Een eigen activiteit toevoegen.** Kies **Activiteit toevoegen** in de kalender (bewerker en beheerder). De activiteit begint als idee. Bij een cursus of training kies je het soort, de variant en de datum van de eerste les. Die datum moet op de weekdag van de variant liggen: bij zaterdag een zaterdag, bij woensdag een woensdag. Anders staat er een melding bij het veld en bewaart de planner niets. De tijden van een cursus volgen de variant. Laat **Tot en met** leeg voor een activiteit van één dag. Bij **Niveau** kies je 0 tot en met 3: het aantal kano-tekens dat de activiteit op de site krijgt. 0 is geen teken en ook de waarde als je niets kiest. Dezelfde keuze staat bij een vaste activiteit en gaat mee naar elk idee. Ook de keuzes voor WordPress (categorieën, tags, locatie en organisator) kies je hier, onder **Voor WordPress**. Bij een cursus of training selecteert de planner de categorie **Opleidingen** voor, zoals bij een vaste activiteit.

**Keuzes voor WordPress.** Een idee kent de keuzes van zijn vaste activiteit en je wijzigt ze per activiteit zolang de status idee is. Daarna (klaar, concept, op de site) zijn ze alleen te lezen en weigert de planner een wijziging. Bij een activiteit van de site toont de planner wat de site heeft. In het planningslog staan categorieën, tags en locatie met het oude en het nieuwe `wp_id`; bij de organisator staat alleen dat hij gewijzigd is. Een organisator verdwijnt 5 jaar na de einddatum van de activiteit uit de planner.

**Een idee wijzigen.** Open het idee en kies **Opslaan**. Elke wijziging met de hand aan een idee van een vaste activiteit beschermt dat idee: de planner rekent het niet meer opnieuw uit als je de vaste activiteit wijzigt, ook als de datum gelijk bleef. Dat staat in het scherm bij het formulier.

**Een andere datum kiezen.** Staat een idee op een datum die je niet wilt, open het idee en kies **Andere datum** (bewerker en beheerder). De planner toont hooguit drie voorstellen, elk met een reden, zoals "zelfde weekdag, een week later, geen botsing". De voorstellen liggen tot zes weken voor of na de oude datum en niet voor vandaag. Ze vallen niet in een vakantie of lang weekend en geven geen enkele waarschuwing. De volgorde is: eerst dezelfde weekdag, dan de kleinste afstand, bij gelijke afstand de latere datum. Bij een cursus of training gaan de voorstellen over de datum van de eerste les, op dezelfde weekdag, en gelden de voorwaarden voor alle vier de lessen. Zijn er minder dan drie datums zonder botsing, dan staan er minder voorstellen, met uitleg. Kies **Kies** bij een voorstel om de datum te zetten. Zo'n wijziging telt als een wijziging met de hand: het idee is daarna beschermd. Een eigen datum kiezen kan ook: wijzig het veld **Datum** en kies **Opslaan**. De waarschuwingen verschijnen dan, maar houden je niet tegen.

**Dit jaar niet.** Gaat een idee van een vaste activiteit dit jaar niet door, open het idee en vul bij **Dit jaar niet** een reden in (hooguit 200 tekens, mag leeg). Kies **Dit jaar niet** (bewerker en beheerder). Het idee verdwijnt uit de kalender en telt niet meer mee voor de waarschuwingen van andere activiteiten. Het blijft grijs staan in **Mogelijkheden** (voor elke rol), met wie het koos, wanneer en de reden. Het idee is dan niet te wijzigen, op klaar te zetten of te verzetten. Het volgende jaar maakt de planner vanzelf een nieuw idee. Een eigen activiteit heeft deze knop niet: verwijder haar. De planner bewaart wie het koos en de reden hooguit 5 jaar na de einddatum van de activiteit; bestaat het account niet meer, dan staat er **verwijderd account**.

**Toch plannen.** Kies op de pagina van zo'n idee **Toch plannen** (bewerker en beheerder). De planner zet het idee terug op de oude datum als die nog vrij is: niet voor vandaag, niet in een vakantie of lang weekend en zonder waarschuwing, dezelfde voorwaarden als bij **Andere datum**. Anders zet ze het op het eerste voorstel van **Andere datum**; zo'n datum telt als een wijziging met de hand, dus het idee is daarna beschermd. Is er geen enkele datum die voldoet, dan blijft het idee grijs en zegt de planner dat. Beide handelingen staan in het planningslog van het idee (`activiteit.dit_jaar_niet` met de reden, `activiteit.toch_gepland`).

**Meeschuiven.** Hangt een andere vaste activiteit met de vorm `relatief` van dit idee af, direct of via een tussenstap, dan vraagt de planner of ze meeschuiven. Bij **Andere datum** staat het vinkje **Schuif de ideeën mee die van deze activiteit afhangen** bij elk voorstel. Wijzig je zelf het veld **Datum** en kies je **Opslaan**, dan slaat de planner nog niets op: je ziet het formulier opnieuw, met je invoer, de lijst van ideeën met hun oude en nieuwe datum en het vinkje. Kies daarna nogmaals **Opslaan**. Heeft de wijziging geen andere datum of hangt er niets van af, dan is **Opslaan** één stap. Het vinkje staat standaard uit. Met het vinkje aan schuiven die ideeën evenveel dagen als dit idee mee, met de lijst en de nieuwe datums erbij. Alleen ideeën van hetzelfde jaar, met status idee, die je niet met de hand wijzigde en die niet voor vandaag liggen, schuiven mee, en alleen als je het eerste idee van de vaste activiteit verzet (bij een reeks het eerste van het jaar). Een cursus of training begint na het schuiven op de eerstvolgende dag van haar variant. Elk idee dat meeschuift, is daarna beschermd en kan een waarschuwing krijgen. Per idee staat er een regel `activiteit.meegeschoven` in het planningslog, ook onder het eerste idee. Met het vinkje uit blijft alles staan.

**Waarschuwingen.** Botst een datum met iets anders, dan staat er een waarschuwing met haar code. Je ziet haar al tijdens het invullen onder het datumveld: kies of wijzig soort, variant, datum, einddatum of tijd en na een korte pauze (een derde seconde) verschijnt de tekst, zonder dat je iets opslaat. Dezelfde tekst staat na het opslaan bij het datumveld van de activiteit. Werkt het script niet (bijvoorbeeld omdat je browser het uit heeft) of lukt het ophalen niet, dan blijft de tekst staan die er was en zie je de waarschuwing na het opslaan. Iedereen ziet haar in de kalender, in tekst en niet alleen in kleur. Een waarschuwing houdt niemand tegen: opslaan gaat altijd door en jij kiest of je de datum houdt. Bij een cursus of training toetst de planner elke les apart; een activiteit van meer dagen per dag. De waarschuwingen:

| Code | Wanneer |
|------|---------|
| W1 | Een open dag tijdens een evenement in de stad (ook een geschat evenement, dat staat erbij), een vakantie of een lang weekend. |
| W2 | Een gevorderdencursus in dezelfde week (maandag tot en met zondag) als een training of techniektraining. Een beginnerscursus mag wel. Beide activiteiten krijgen de waarschuwing. |
| W3 | Een cursus op de dag van een open dag. Beide activiteiten krijgen de waarschuwing. |
| W4 | Een activiteit van 24 december tot en met 1 januari, de week van Kerst. |
| W5 | Een techniektraining op vrijdag, de avond van de clubavonden. |
| W6 | Een datum in een vakantie of lang weekend. Alleen een idee van een vaste activiteit die bewust niet overslaat, krijgt hem niet, zolang je het idee niet met de hand wijzigt; elke wijziging telt, ook een andere naam. Een eigen activiteit en elke les van een cursus of training krijgen hem wel. |
| W7 | Een datum na de laatst bekende vakantie, of er is nog geen vakantie bekend. Voeg de vakanties toe onder **Vakanties**. |
| W8 | Een activiteit op dezelfde dag en tijd als een wekelijkse tocht. Een activiteit zonder tijd, of van meer dagen, telt op elke dag als hele dag. |

W2 en W3 vergelijken met alle andere activiteiten, in elke status. Een vakantie of evenement dat je hebt verwijderd, geeft geen waarschuwing. De lange weekenden rekent de planner zelf uit; een verwijderde feestdag haalt het lange weekend niet weg.

**Klaar en terug.** Zet een idee op klaar met **Zet op klaar** als datum, tijd en tekst kloppen. Een activiteit die klaar is, is alleen te lezen. Kies **Terug naar idee** om haar weer te wijzigen; dat kan niet meer als er een opdracht voor de site is. Elke wissel staat in het log. De status op de site krijgt een activiteit als de planner haar op dajaks.nl vindt (de planner leest de site met een integratiecontainer); de status concept krijgt een activiteit met **Klaar voor de site** (zie hieronder). Zo'n activiteit is alleen te lezen: de site is leidend.

**Klaar voor de site (beheerder).** Kies **Klaar voor de site** onder Beheer. De pagina toont de activiteiten met status klaar. Vink de activiteiten aan en kies **Zet de gekozen activiteiten klaar als concept**: de planner maakt per activiteit een opdracht (bij een cursus vier, een per les) en zet de status op concept. De container zet het concept in WordPress klaar; de stand per opdracht staat in de tabel eronder, met het kenmerk. Is een opdracht mislukt of onzeker en staat de activiteit nog op concept, kies dan **Opnieuw openen**: de container probeert het nog eens, met hetzelfde kenmerk. **Lees de site nu** vraagt de container de site direct te lezen. Staat `CONCEPTEN_INGESCHAKELD` op `uit`, dan staat bovenaan dat klaarzetten uit staat en ontbreekt de knop.

**Concept terugzetten (beheerder).** Blijft een concept liggen, open dan de activiteit en kies **Zet terug op klaar**. Dat kan niet zolang er een open opdracht is: wacht tot de container klaar is. Kies daarna op **Klaar voor de site** dezelfde activiteit opnieuw: de planner opent dezelfde opdracht met hetzelfde kenmerk, zodat er geen tweede concept ontstaat. Bij een cursus gaan alleen de lessen die nog niet op de site staan opnieuw. Een activiteit met een opdracht kan niet terug naar idee; WordPress is leidend.

**Verwijderen.** Een eigen activiteit met status idee verwijder je met **Verwijderen** en de knop met de naam erop. Een idee van een vaste activiteit kan niet weg: de planner stelt het elk jaar voor. Wijzig of verwijder de vaste activiteit als ze niet terugkomt. Een activiteit die klaar is, zet je eerst terug naar idee.

**Planningslog.** Kies **Planningslog** (bewerker en beheerder) voor de nieuwste 50 regels met **Ouder** en **Nieuwer** om te bladeren. Het filter **Vaste gegevens door bewerkers** toont alleen wijzigingen van vaste activiteiten, vakanties, evenementen en feestdagen door een account dat op dat moment bewerker was. Onder elke activiteit staat haar eigen log. De kijker ziet geen log.

## Vakanties, evenementen, feestdagen en tochten

Bewerkers en beheerders zien bovenaan **Vakanties**, **Evenementen** en **Feestdagen**; alleen de beheerder ziet **Tochten**. Kijkers zien vakanties, feestdagen en tochten in de kalender (zie Kalender en activiteiten); evenementen staan er niet in en geven een waarschuwing (W1, zie Kalender en activiteiten).

**Toevoegen.** Vul bij Vakanties of Evenementen het formulier in en kies **Toevoegen**. Je geeft een naam en een begin- en einddatum (beide dagen tellen mee); bij een evenement kies je ook zeker of geschat. Klopt een veld niet, bijvoorbeeld een einddatum voor de begindatum, dan staat de uitleg bij dat veld en bewaart de planner niets.

**Wijzigen en verwijderen.** Kies **Wijzigen** in de rij en daarna **Opslaan**. Bij **Verwijderen** bevestig je met de knop met de naam erop. Een rij die je zelf toevoegde (herkomst Hand) verdwijnt echt. Een vakantie die de planner zelf van de rijksoverheid las (herkomst Import), en net zo een evenement van Uit Dordrecht, telt na een wijziging als Aangepast, en een verwijderde rij blijft weg: een volgende lezing overschrijft ze niet. De planner leest de schoolvakanties van regio midden en heel Nederland elke dag zelf, zodra de koppeling op de server draait (volgt met M3-11); je hoeft ze dan niet in te typen. Trekt de rijksoverheid een vakantie later in, dan blijft ze in de planner staan tot je haar verwijdert.

**Ideeën schuiven mee.** Voeg je een vakantie toe, of wijzig of verwijder je er een, dan rekent de planner direct de ideeën uit van elke vaste activiteit met overslaan, en van wat er via Relatief van afhangt. Een idee in de nieuwe vakantie schuift per week op tot een vrije dag; een idee dat door een verwijderde vakantie weer vrij is, gaat terug. Net als bij het opslaan van een vaste activiteit blijven een idee dat een bewerker met de hand wijzigde, een idee op dit jaar niet, een activiteit vanaf klaar en eerdere ideeën staan. Een vakantie die de planner zelf las, verschuift de ideeën bij de volgende nachtelijke run van de worker; tot dan toont W6 de botsing. De worker verwijdert daarbij geen idee.

**Tegelijk wijzigen.** Wijzigt iemand anders tegelijk dezelfde planning, of werkt de worker net de ideeën bij, dan wacht de planner hooguit 10 seconden. Lukt het dan nog niet, dan slaat ze niets op en zegt ze dat: "De planner werkt op dit moment de ideeën bij. Er is niets opgeslagen. Probeer het over een minuut opnieuw." of "Iemand anders wijzigde dit tegelijk. Er is niets opgeslagen. Open de pagina opnieuw en sla nog eens op." Dat geldt voor vaste activiteiten, vakanties en het wijzigen van activiteiten. Ook bij evenementen, feestdagen en tochten krijg je bij een gelijktijdige wijziging die tweede melding in plaats van een foutpagina.

**Feestdagen.** De worker voegt elke nacht de ontbrekende feestdagen toe, tot 18 maanden vooruit. Zelf toevoegen kan niet. Wijzig je naam of datum (binnen hetzelfde jaar), dan blijft dat zo. De lijsten tonen rijen vanaf 1 januari van dit jaar.

**Tochten (beheerder).** Vul naam, weekdag, begin, eind en periode in: het hele jaar of alleen in de zomertijd. De kalender toont ze als lichtblauw vlak in het raster.

Elke wijziging staat met oud en nieuw in het planningslog (zie Kalender en activiteiten).

## Account instellen en inloggen

Een beheerder maakt je account aan en geeft je een link. De link werkt één keer en 24 uur. Je kiest een passkey, of een wachtwoord met een authenticator-app op je telefoon, zoals Google Authenticator of Microsoft Authenticator. De andere methode voeg je later toe in Profiel (zie hieronder). Een passkey is de veiligste keuze: je gebruikt de vingerafdruk, het gezicht of de pincode van je apparaat en hoeft niets te onthouden.

**Account instellen met een passkey**

1. Open de link.
2. Kies **Passkey instellen** en bevestig met de vingerafdruk, het gezicht of de pincode van je apparaat.

Daarna ben je ingelogd. De knop **Passkey instellen** staat er alleen als je browser passkeys ondersteunt en JavaScript aan staat.

**Account instellen met wachtwoord en authenticator-app**

1. Open de link.
2. Kies een wachtwoord van minstens 12 tekens. Het mag niet gelijk zijn aan je naam.
3. Scan de QR-code met de app. Lukt dat niet, typ dan de sleutel onder de QR-code in de app.
4. Typ de code van zes cijfers uit de app en kies **Account instellen**.

Daarna ben je ingelogd. Meldt de pagina dat de link ongeldig, verlopen of al gebruikt is, vraag dan een beheerder om een nieuwe link.

**Inloggen en uitloggen**

Heb je een passkey, open dan de planner en kies **Inloggen met passkey**. Kies je passkey en bevestig op je apparaat. Je vult geen naam in. Heb je een wachtwoord, vul dan je naam, wachtwoord en de code uit de app in en kies **Inloggen**. Een code werkt één keer: wacht op de volgende code als je net bent ingelogd. Je blijft maximaal 12 uur ingelogd. Kies rechtsboven **Uitloggen** als je klaar bent.

Een passkey werkt ook als het wachtwoord een kwartier is geblokkeerd na vijf foute pogingen. Een geblokkeerd account kan niet inloggen, ook niet met een passkey.

## Profiel: je inlogmethodes

Kies rechtsboven je naam om je Profiel te openen. Alle rollen hebben het. Je ziet er je methodes: een wachtwoord met authenticator-app en je passkeys, met de datum van toevoegen en van het laatste gebruik.

**Een passkey toevoegen.** Kies **Passkey toevoegen** en bevestig op je apparaat. Gebruik per apparaat een eigen passkey. Registreer je hetzelfde apparaat nog eens, dan meldt je browser dat die passkey al bestaat.

**Een wachtwoord met authenticator-app toevoegen.** Heb je nog geen wachtwoord, dan staat onder Profiel een formulier. Kies een wachtwoord, scan de QR-code, typ de code van zes cijfers en kies **Wachtwoord toevoegen**. Pas na een juiste code is het wachtwoord ingesteld.

**Een methode intrekken.** Kies de knop met het woord **intrekken** bij de methode, bijvoorbeeld **Wachtwoord intrekken** of **Passkey 1 intrekken**. Je andere sessies, bijvoorbeeld op je telefoon, eindigen direct; je blijft op dit apparaat ingelogd. Je kunt de enige methode die je hebt niet intrekken: de knop staat er dan niet en de planner legt uit dat je eerst een andere methode toevoegt.

**Een recente inlog.** Een methode toevoegen of intrekken kan alleen binnen 10 minuten na je inlog. Is je inlog ouder, dan toont Profiel een melding met de knop **Opnieuw inloggen**. Na het inloggen kom je terug in Profiel en voer je de handeling uit.

## Wat mag welke rol

Elk account heeft één rol. De beheerder wijst de rol toe (zie Accounts beheren); een wijziging geldt bij je volgende klik, je hoeft niet opnieuw in te loggen. Een pagina die niet bij je rol hoort, toont de melding dat je hier geen rechten voor hebt.

| Handeling | Kijker | Bewerker | Beheerder |
|-----------|--------|----------|-----------|
| Inloggen, de startpagina openen en uitloggen | ja | ja | ja |
| Kalender en een activiteit bekijken | ja | ja | ja |
| Lijst met mogelijkheden en dashboard bekijken | ja | ja | ja |
| Eigen inlogmethodes beheren in Profiel | ja | ja | ja |
| Activiteiten plannen en wijzigen (ook de keuzes voor WordPress), een andere datum kiezen, dit jaar niet en toch plannen, vaste activiteiten aanpassen | nee | ja | ja |
| Vakanties, evenementen en feestdagen aanpassen | nee | ja | ja |
| Planningslog bekijken | nee | ja | ja |
| Wekelijkse tochten instellen, activiteiten klaarzetten voor de site (**Klaar voor de site**) en een concept terugzetten op klaar | nee | nee | ja |
| Accounts, tokens, technisch log en status | nee | nee | ja |

Nu werken de startpagina, de kalender, Profiel en uitloggen voor iedereen, het wijzigen van activiteiten, het planningslog, Vaste activiteiten, Vakanties, Evenementen en Feestdagen voor bewerker en beheerder, en Tochten, Accounts, Tokens, het technische log en de status voor de beheerder (`documentatie/beheer/log-en-status.md`). De lijst met mogelijkheden (**Mogelijkheden**, `/mogelijkheden`) werkt voor iedereen. Het dashboard (de startpagina) werkt voor iedereen. De andere onderdelen volgen met latere stories; een onderdeel is voor bewerkers en kijkers pas open als het bewust voor hun rol is vrijgegeven.

## Robottokens bekijken en intrekken (beheerders)

Alleen een beheerder ziet de link **Tokens** bovenaan. Het scherm toont de robottokens van de integratiecontainers: naam, rechten, whitelist, vervaldatum, wanneer het token laatst is gebruikt en de status (**Actief**, **Verlopen** of **Ingetrokken op**). De waarde van een token staat nergens op het scherm. Een token maak je op de server met `flask token robot` (zie `documentatie/beheer/tokens.md`).

Kies **Intrekken** bij een token en daarna de knop met de naam erop. Intrekken vraagt een inlog van maximaal 10 minuten oud. Is hij ouder, dan stuurt de planner je naar het inlogscherm en kom je daarna terug op Tokens; kies dan nog een keer Intrekken. Een ingetrokken token werkt direct niet meer en komt niet terug. De planner schrijft de logregel `token.ingetrokken`.

Op de statuspagina staat een waarschuwing als een token binnen 31 dagen verloopt.

## Accounts beheren (beheerders)

Alleen een beheerder ziet de link **Accounts** bovenaan en kan het scherm openen. Het toont alle accounts met rol en status: **Actief**, **Wacht op instellen** (de uitnodiging is nog niet gebruikt), **Vergrendeld** of **Geblokkeerd**.

**Vergrendeld.** Na vijf foute pogingen achter elkaar (een fout wachtwoord, of een foute code van de authenticator-app na een goed wachtwoord) kan het account 15 minuten niet inloggen met een wachtwoord. Dat is de vergrendeling. Inloggen met een passkey blijft werken. Het scherm toont onder de lijst een korte uitleg zolang een account vergrendeld is. Daarna staat het account weer op **Actief**. Wil je het eerder oplossen, kies dan **Herstellen**: dat heft de vergrendeling op, maar wist ook het wachtwoord, de authenticator-app en de passkeys, dus de gebruiker stelt alles opnieuw in. **Deblokkeren** heft de vergrendeling niet op; dat werkt alleen bij een geblokkeerd account. Een geblokkeerd account toont **Geblokkeerd**, ook als het vergrendeld is.

**Een handeling vraagt een recente inlog.** Uitnodigen, een rol wijzigen, blokkeren, deblokkeren, verwijderen en herstellen werken alleen als je inlog niet ouder is dan 10 minuten. Is hij ouder, dan stuurt de planner je naar het inlogscherm. Na het inloggen toont de planner de handeling die je wilde doen. Kies **Uitvoeren** om haar af te ronden, of **Annuleren**. Open je het scherm Accounts opnieuw, of wacht je langer dan 10 minuten, dan vervalt de handeling.

**Uitnodigen.** Vul de naam in, kies een rol (er is geen voorkeur) en kies **Uitnodigen**. De planner toont één link. Die staat maar één keer op het scherm: kopieer hem en geef hem persoonlijk door. De link werkt één keer en 24 uur. Een nieuwe link voor dezelfde persoon vervangt de vorige. Nodig dan opnieuw uit met de rol die het account al heeft: een andere rol weigert de planner. Wijzig de rol in de lijst **Alle accounts**. Heeft een naam al een account met inlogmethode, dan weigert de planner en gebruik je **Herstellen**.

**Rol wijzigen.** Kies in de rij van het account een rol en kies **Rol wijzigen**. De wijziging geldt bij de volgende klik van dat account, zonder nieuwe inlog.

**Blokkeren en deblokkeren.** Een geblokkeerd account kan niet inloggen en zijn lopende sessie eindigt bij de volgende klik. Wie probeert in te loggen, krijgt dezelfde melding als bij een fout wachtwoord. Een openstaande uitnodiging vervalt. **Deblokkeren** heft de blokkade op; het account houdt zijn wachtwoord, authenticator-app en passkeys.

**Herstellen.** Kies **Herstellen** in de rij van een actief account en bevestig met **Herstellink maken voor ...**. Het wachtwoord, de authenticator-app en de passkeys van dat account werken daarna niet meer en lopende sessies eindigen. De planner toont één link die werkt als een uitnodiging: de gebruiker kiest een nieuwe passkey, of een nieuw wachtwoord met een authenticator-app. De rol blijft zoals hij was. Een geblokkeerd account herstel je pas na deblokkeren.

**Verwijderen.** Kies **Verwijderen** en bevestig. Het account verdwijnt definitief. Zijn naam blijft in het technische log.

**Wat niet kan.**

- Je blokkeert, verwijdert of herstelt je eigen account niet. Vraag dat aan een andere beheerder.
- Je wijzigt de rol van het laatste actieve beheerdersaccount dat kan inloggen niet. Maak eerst een andere beheerder en laat die zijn account instellen: een beheerder zonder ingestelde inlogmethode telt niet mee.
- Maak je jezelf bewerker terwijl er een andere beheerder is, dan geldt dat direct: je hebt de beheerpagina's bij je volgende klik niet meer.

Elke handeling staat in het technische log (link **Log** bovenaan), met wie het deed en bij welk account. Kan geen beheerder meer inloggen, dan herstelt iemand met servertoegang een beheerder (`documentatie/beheer/installatie.md`).

**Gaat het mis?**

| Melding | Wat te doen |
|---------|-------------|
| Inloggen is mislukt | Controleer naam, wachtwoord en code. De melding noemt niet welk van de drie fout is. |
| Na vijf fouten geblokkeerd | Wacht 15 minuten. Het account is dan geblokkeerd, ook met de juiste gegevens. |
| Geen rechten voor deze pagina | Je rol mag dit niet. Vraag een beheerder om een andere rol als je dit nodig hebt. |
| Telefoon kwijt | Heb je nog een andere methode, log dan daarmee in en trek in Profiel de methode van de telefoon in. Heb je die niet, vraag dan een beheerder om een herstellink (zie Accounts beheren). Je wachtwoord, je oude authenticator-app en je passkeys werken dan niet meer; je stelt je account opnieuw in. |
| Inloggen met een passkey is mislukt | Probeer het opnieuw, of log in met wachtwoord en code als je die hebt. De melding is altijd dezelfde, ook als je account geblokkeerd is. |
| De knop Inloggen met passkey ontbreekt | Je browser ondersteunt geen passkeys, of JavaScript staat uit. Log in met wachtwoord en code. |
| Dit is je enige inlogmethode | Voeg in Profiel eerst een andere methode toe voordat je deze intrekt. |
| Account geblokkeerd | Inloggen geeft dezelfde melding als bij een fout wachtwoord. Vraag een beheerder of je account is geblokkeerd. |
