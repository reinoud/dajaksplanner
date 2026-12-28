# Terugblik Bedrock, M3-06 Andere datum (#93)

Datum: 2026-12-28. Taak: voorstellen voor een andere datum en meeschuiven bij `relatief`.

## Wat ging goed
- De opdracht noemde de ontwerppunten vooraf (geen migratie, één plek voor het vinkje, aparte endpoints per rol, testklok), dus er was niets te kiezen dat het ontwerp raakte.
- De pure laag hergebruikt `waarschuwingen_van`: een voorstel is een datum zonder enige waarschuwing, dus er is geen tweede set regels om bij te houden.
- De suite slaagde in één run: 1590 geslaagd, 0 mislukt, 0 overgeslagen; de laatst toegevoegde test (vandaag-filter) draaide daarna apart en slaagde.

## Wat kon beter
- Ik las bij twee verwachte voorstellijsten de uitkomst fout uit het hoofd (Pasen in de laatste les van een cursus; gelijke afstand 21 dagen). De code was goed, mijn verwachting niet. Rekenen met een script vóór het schrijven van de test had twee rondes bespaard.
- Een `cat > bestand` zonder heredoc bleef op stdin wachten en blokkeerde een tool-aanroep twee minuten.
- De maandnaam in `dag_tekst` is de eerste drie letters (`maa`, niet `mrt`); dat wist ik niet en kostte een testronde.

## Wat deed je zelf goed
- Elk getal in de unittests is afgeleid van een benoemd lang weekend of feestdag en staat als commentaar bij de test.
- Een test bewaakt dat wijziging en meeschuiven samen slagen of samen mislukken (logfout in het tweede idee laat alles terugdraaien).
- Een test voor de regel "niet voor vandaag" kwam erbij nadat ik zag dat geen test die filter bewaakte.

## Wat heb je onderweg verbeterd
- `wijzigen` geeft nu rij en verschuivingen terug, zodat de melding na het opslaan de meegeschoven ideeën noemt.
- Het vinkje en de uitleg staan in één macro (`_meeschuiven.html`), gebruikt in het formulier en bij elk voorstel.

## Wat kan structureel beter
Gemaakte keuzes en open punten voor de regie:
- De voorvertoning in het formulier toont de huidige datums van de ideeën die meeschuiven, niet de nieuwe: de nieuwe datum hangt af van wat de bewerker invult. Bij **Andere datum** staan oud en nieuw wel. Na het opslaan noemt de melding de nieuwe datums. ADR-016 zegt "met hun nieuwe datum"; leg vast of dit volstaat.
- Een voorstel ligt niet voor vandaag (niet in ADR-016, wel redelijk). Een cursus of training blijft op de weekdag van zijn variant.
- Het filter "dit jaar niet" (M3-07) ontbreekt nog in `afhankelijke_ideeen`; daar staat een `shortcut:`-regel.
- Het slot voor ideeën (ADR-016, M3-04) bestaat nog niet; `schuif_mee` vergrendelt de rijen met `FOR UPDATE`, na de rij van het idee zelf.
- Open punt A en B staan elk op één plek (`MEESCHUIVEN_STANDAARD`, `_verschoven` in `app/domein/verzetten.py`).

Regel voor een volgende opdracht: "Laat verwachte datums in een test eerst met een script uit de planregels rekenen en lees de weekdag en de lange weekenden af voordat de test wordt geschreven; noem dat `dag_tekst` de maand met drie letters toont (maa, mei)."

## Vervolg: bevestigingsstap in het formulier
Besluit regie: de voorvertoning toont de nieuwe datums, op de server. De eerste POST naar `opslaan` zonder `keuze` slaat niets op als de datum verandert en er ideeën meeschuiven (`activiteiten.meeschuivers_bij`); het formulier komt terug met invoer, lijst oud naar nieuw en het vinkje (standaard uit). De tweede POST draagt `keuze=ja` en slaat op. De open vraag over de voorvertoning in de eerdere paragraaf is daarmee opgelost. Eén eigen fout: ik koos in de test een idee dat zelf een afhankelijke had als voorbeeld van "niets dat meeschuift".
