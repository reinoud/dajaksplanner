# Terugblik Bedrock, M3-05 Evenementen van Uit Dordrecht (#92)

**Datum:** 2026-12-28
**Taak:** integratie-uitdordrecht, `PUT /api/v1/bronnen/evenementen`, migratie 0016, status, testopstelling WordPress, draai.sh.

## Wat ging goed

- Het patroon van M3-03 droeg bijna alles: verkeer, `Mislukt`, `lees_body`, `taakrun`, de keten-fixture. De import van vakanties en evenementen deelt nu één functie `_importeer`.
- De testopstelling liet zien wat de echte aanroep niet kon: een lege categorie geeft 200 met `total_pages: 0`, een onbekende categorie 400, en titels komen HTML-gecodeerd (`&amp;`).
- Alle mutanten op de genoemde punten zijn gedood; volledige suite 2140 geslaagd, 0 mislukt, 0 overgeslagen.

## Wat kon beter

- Mijn eerste nepevenementen hadden `van` na `tot` (begin 22:00 UTC is de volgende dag in Nederland). Een rooktest met de echte leescode ving het; dat had vóór het schrijven van de nepbron gekund.
- The Events Calendar maakt een evenement van de hele dag niet aan met lege uurvelden en meldt dat niet. Het seedscript stopt nu met een fout als een evenement niet ontstaat.
- Een mutant die alleen de herkomstcontrole in de `if` weghaalt, leeft: het `WHERE` vangt het op. Dat is dubbele bescherming, geen gat; de mutant die beide weghaalt, faalt op vier tests.

## Wat deed ik zelf goed

- Het formaat één keer gelezen, het antwoord alleen in de scratchpad, en de rest getoetst op de testopstelling.
- Rechten van 0016 getoetst als de rol zelf (`SET LOCAL ROLE planner_api`), ook na de downgrade, naast `has_column_privilege`.
- In draai.sh het CMD gebruikt voor de proef van de wachtweek en een eenmalige `lees_en_stuur` in hetzelfde image voor lezen en doorgeven, zodat er geen productie-instelling bijkwam om de week over te slaan.

## Wat heb ik onderweg verbeterd

- `events` als object in plaats van lijst liet de lezing stil slagen; nu `site_onleesbaar`.
- Status van één bron naar een tabel `LEZINGEN` met een eigen drempel per bron.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Als een ADR een drempel noemt die niet past bij een besluit uit een andere ADR (zoals 3 dagen in ADR-010 bij een weekbron uit ADR-017), kies de agent een waarde, meldt die en past de ADR niet zelf aan."
- Zet in de opdracht: "Een container die na een start wacht, toets je in draai.sh met het CMD op het wachten en met een eenmalige aanroep in hetzelfde image op het lezen; voeg geen instelling toe die het wachten overslaat."

## Tweede ronde: alle categorieën leeg

Besluit van de regie: een lezing zonder evenementen is geslaagd, met nul aantallen (ADR-017). Ik koos de kleinste weg: de container stuurt dan één aanroep met een lege lijst, en `PUT /api/v1/bronnen/evenementen` aanvaardt 0 tot 1000 evenementen. Zo komt er een run `geslaagd` in `taakrun` zonder aparte code voor een lege lezing, en telt hij mee voor de drempel van 8 dagen. De vakanties houden 422 en `site_leeg`. Mijn eerste keuze voor `site_leeg` kwam uit de analogie met de vakanties, terwijl de ADR het letterlijk anders zei; die tekst had ik als leidend moeten nemen. Drie mutanten (container weer zonder lege aanroep, weer `site_leeg`, API weer 422) falen op de nieuwe tests.

Zet in de opdracht: "Waar een ADR een geval letterlijk regelt (zoals 'geen evenementen: geen storing'), volgt de agent die tekst, ook als een ander patroon in de code anders werkt."

## Derde ronde: herstel na aegis en sentinel

Aegis vond een `OverflowError` bij een datum in het jaar 9999 die door beide lagen heen ging; mijn afvanglijst kwam letterlijk uit `rijksoverheid.py` en ik had niet gekeken welke fouten `astimezone` aan de rand kan geven. Nu staat `OverflowError` in de lijst en meldt `lees_en_stuur` elke andere fout bij het lezen als `site_onleesbaar` met alleen het type, voor beide bronnen. Een naam boven 100 tekens kort de container nu in tot 99 tekens en `…`, na het decoderen van de entiteiten, zodat zo'n evenement zijn botsing blijft tonen. De zin over de zomertijd in de README van de testopstelling klopte alleen op de dag dat ik hem schreef; die is weg. Vijf mutanten falen op de nieuwe tests.

Zet in de opdracht: "Een lus die eindeloos draait, krijgt rond elke stap een vangnet voor elke uitzondering, met alleen het type in de log; test dat met een stap die RuntimeError geeft."
