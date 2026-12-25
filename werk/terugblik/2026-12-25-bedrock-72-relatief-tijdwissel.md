# Terugblik: #72 relatief vanaf tijdwissel

Datum: 2026-12-25. Taak: de vorm `relatief` rekent ook vanaf het begin van de zomer- of wintertijd (Bedrock).

## Wat ging goed
- De opdracht noemde bestanden, besluit en omgeving precies; geen heen en weer.
- Eén keuzelijst `basis_id` met "zomertijd" en "wintertijd" als waarde hield formulier, route en template vrijwel ongewijzigd.

## Wat kon beter
- De testklokken verschillen (web 2026-12-01, taak 2026-12-23); ik rekende eerst met het verkeerde venster en moest twee verwachtingen bijstellen.
- De formulierhelper `maak` voegt `DERDE_DINSDAG` samen met de invoer; een relatief zonder weekdag moest alle weekdagvelden expliciet leegmaken.

## Wat deed je zelf goed
- Verwachte data staan in een tabel uit een kalender, niet uit de code zelf, zodat de test onafhankelijk blijft.
- Kolomrechten bleken tabelbreed (0009); dat staat in de migratie en een test controleert het na upgrade en downgrade.

## Wat heb je onderweg verbeterd
- Testverwachtingen aangepast aan het venster van de klok; de test op "zomertijd " (met spatie) geschrapt, want `lees` strip de invoer al.

## Wat kan structureel beter in de opdracht
- Noem bij datumtests de klok en het venster van de test, en dat `maak` een vaste invoer meegeeft.

## Regel voor de regie
Zet in de opdracht: bij tests met een venster staat de klokdatum van het testbestand erbij (web 2026-12-01, taak 2026-12-23), en `maak` in `tests/test_vaste_activiteiten.py` vult weekdagvelden vooraf in.
