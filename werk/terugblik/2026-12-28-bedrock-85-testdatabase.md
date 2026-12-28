Datum: 2026-12-28. Taak: issue #85, test van verwijderde vakantie faalt soms in de volledige suite.

## Wat ging goed
De oorzaak bleek aan te tonen: de test zocht "W1" in de hele HTML, en het CSRF-token (nieuw per sessie) bevat dat in 1,07 procent van de gevallen (20.000 tokens met de echte `generate_csrf`). Beide suiteruns: 1549 geslaagd, 0 overgeslagen, op dezelfde database.

## Wat kon beter
Ik ging eerst uit van de hint in de opdracht (restrijen, worker, twee runs) en heb twee runs op één database uitgeprobeerd voordat ik naar de HTML keek. De assertie zelf had ik eerder moeten lezen.

## Wat deed je zelf goed
Geen oorzaak aangenomen op de plausibele hypothese; elk punt uit de opdracht is uitgesloten met de code of een proef. Eenzelfde patroon op een tweede plek (regel 943) meegenomen.

## Wat heb je onderweg zelf verbeterd
Ik zette twee keer een tijdelijke reproductie kort in `tests/` om de fixtures te kunnen importeren, tegen de afspraak; direct verwijderd. Een logbestand (`bg.txt`) belandde in de worktree doordat mijn env-script `cd` deed; verwijderd, niet gestaged.

## Wat kan structureel beter
- Zet in de opdracht: "Zoek op een code als 'W1' in HTML nooit kaal; zoek op de zichtbare tekst ('Waarschuwing W1'), want tokens bevatten willekeurige tekens."
- Zet in de opdracht: "Een script in de scratchpad dat naar de worktree cd't, schrijft logbestanden met een absoluut scratchpadpad."
