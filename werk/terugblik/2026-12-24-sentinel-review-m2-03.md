# Terugblik sentinel, review M2-03 (#22)

**Datum:** 2026-12-24
**Taak:** review van de gestagede wijziging op `fix/22-rol-uitnodigen`: opnieuw uitnodigen met een andere rol weigeren. Oordeel: akkoord.

## Wat ging goed

De opdracht noemde de leidende bron (ADR-015 v1.3.0), de testdatabase en hoe een reproductie buiten `tests/` draait. Daardoor kon ik direct beginnen. De diff is klein en raakt één functie. De volledige suite (346 geslaagd, 0 mislukt, 0 overgeslagen) en ruff draaiden in één keer.

## Wat kon beter

Mijn eerste mutant laadde een kopie van de hele module `app.domein.accounts` in `sys.modules`. Daardoor bestond `AccountFout` twee keer en faalden 44 tests om een reden die niets met de wijziging te maken had. De tweede poging verving alleen de functie `uitnodigen` en hergebruikte de echte `AccountFout`. Toen faalde precies de nieuwe test.

## Wat deed je zelf goed

Ik zocht alle aanroepers van `uitnodigen` op, ook `flask gebruiker uitnodigen` en `seed`. De CLI maakt altijd een beheerder. Een bestaand account zonder methode met een andere rol wordt daar nu ook geweigerd. Dat sluit hetzelfde gat, en de beheerdocumentatie (`installatie.md`) raadt daar al een nieuwe naam aan.

## Wat heb je onderweg verbeterd

Ik heb de mutatietest beperkt tot het vervangen van één functie. Zo blijven klassen en de app-opbouw gelijk aan de echte code.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Laat een test falen door in een scratchpadplugin alleen de gewijzigde functie te vervangen (`accounts.<functie> = mutant.<functie>`), niet de hele module in `sys.modules`; anders bestaan foutklassen dubbel."
