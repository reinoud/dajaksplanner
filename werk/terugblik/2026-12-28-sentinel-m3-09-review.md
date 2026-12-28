# Terugblik Sentinel, review M3-09 Dashboard (#96)

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor M3-09 in de worktree `dajaks_planner-96`, met mutanten.

## Wat ging goed

De grenzen uit het regiecommentaar in #96 stonden in de docstring van de testmodule, met de datums uitgerekend. Daardoor kon ik elke grensmutant direct aan één test koppelen. Zeventien van de achttien Python-mutanten zijn gedood, elk door de test die ervoor bedoeld was.

## Wat kon beter

De bouwer testte de aantallen alleen in de domeinfunctie, met activiteiten van één dag. Daardoor viel de telling op de einddatum niet op, en de getallen in de tabel op de pagina zijn nergens getoetst. De aanname over de linkkleur in de briefing klopte niet: er is geen regel voor `a`, dus de browser kiest de kleur.

## Wat deed ik zelf goed

Ik vervang een functie met een kleine pytest-plugin en een template met een vervangen `FileSystemLoader.get_source`, beide in de scratchpad. Zo bleef de worktree onaangeraakt en draaide elke mutant in ongeveer 5 seconden. Het contrast heb ik met een script uit de tokens berekend, niet uit de screenshot geschat.

## Wat heb ik onderweg verbeterd

Een tochtmutant die via `kal.laad` liep, zou falen op een `BuildError` en niet op de bedoelde assert. Ik heb hem vervangen door een mutant die een tochtregel met de tochtnaam toevoegt, zodat de assert op `count("Dinsdagtocht") == 1` het werk doet.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een grens die per datum telt (begindatum of einddatum) krijgt een testgeval waarin die twee in verschillende maanden of periodes vallen."

Zet in de opdracht: "Elk blok op een scherm krijgt minstens één assert op een getoonde waarde, niet alleen op koppen of aantallen rijen."

Zet in de opdracht: "Noem bij een contrastvraag de CSS-regel waar de kleur vandaan komt; staat er geen, dan geldt de standaardkleur van de browser."
