# Terugblik Sentinel, herreview #206 en #207

**Datum:** 2026-12-31
**Taak:** herreview vóór commit van het herstel van de grens van 3 `POST`'s per opdracht (#206) en de test voor `[` (#207), branch `fix/206-207-concepten`

## Wat ging goed

De brief gaf per gebeurtenis wat de teller doet (verstuurde `POST`, stand 3, stap 1 faalt, melding met 200, mislukte melding, heropenen, herstart). Daardoor werd elke regel één reproductie, en kon ik de verwachtingen uit mijn vorige reproductie direct omzetten. De losse hersteldiff naast de volledige diff hield de toets klein. De opzet voor mutanten uit de vorige review (plugin die alleen de gewijzigde functie vervangt) werkte zonder aanpassing; 21 mutanten liepen in zes minuten.

## Wat kon beter

Beide delen van de suite gingen na 180 seconden naar de achtergrond, ook met een timeout van 600000. Ik wachtte de afloop af voordat ik verder ging. De eerste run faalde omdat de glob `tests/test_[a-l]*.py` in de scratchpad werd uitgevouwen in plaats van in de worktree.

## Wat deed ik zelf goed

Ik voegde eigen mutanten toe voor de volgorde in `verwerk`: de grens vóór stap 1 in plaats van erna. Die mutant overleeft de hele suite en valt alleen op mijn reproducties. Zo kwam een gat in de tests aan het licht dat geen van de voorgeschreven mutanten liet zien. Ik draaide de mutanten pas na de suite, op een eigen database, zodat de suite niet onder extra belasting liep.

## Wat heb ik onderweg zelf verbeterd

In de reproductie voor heropenen telde ik de `POST`'s eerst op de oude nepserver. Na een nieuwe `opstelling` hoort de nieuwe server erbij; dezelfde fout maakte ik in de vorige review, en ik herkende hem nu direct aan de telling van 3.

## Wat kan structureel beter in de opdracht of de afspraken

Bij een tabel met gewenst gedrag per gebeurtenis ontbrak in de bouwopdracht de eis dat elke rij een eigen test heeft die faalt als die rij wegvalt. De rij "stap 1 gebeurt eerst" had geen test.

Zet in de opdracht: "Elke rij in de tabel met gewenst gedrag krijgt een test die faalt als het gedrag van die rij verdwijnt; noem per rij de test, en draai voor de volgorde van stappen een mutant die de volgorde omdraait."
