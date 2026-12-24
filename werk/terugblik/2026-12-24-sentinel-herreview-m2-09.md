# Terugblik: herreview M2-09 (#36), herstel van tests en handleiding

Datum: 2026-12-24. Agent: Sentinel. Oordeel: akkoord.

## Wat ging goed

De opdracht noemde de mutanten letterlijk, met het bestand en de regel. Daardoor kon één script alle vier de mutanten draaien en het bestand na elke run terugzetten. De suite van `tests/test_waarschuwingen.py` draait zonder database in een fractie van een seconde.

## Wat kon beter

De opdracht noemde voor W3 geen regel. Welke assert faalt, moest ik afleiden: alleen de open dag komt in de tak met `else`, dus regel 143.

## Wat deed ik zelf goed

Ik heb niet alleen de mutanten gedraaid, maar ook de handleiding naast de code gelegd: `wijzigen` in `app/domein/activiteiten.py`, het geforceerde `overslaan = False` bij vorm `datum` in `app/domein/vaste_activiteiten.py` en de herkomst van de lange weekenden. Na de mutanten liet `git diff --stat` een schone werkmap zien.

## Wat heb ik onderweg verbeterd

Eerst wilde ik ook de mutanten op `vaste is not None` en `eigen_datum` draaien. De parameters 1 en 4 dekken die al zichtbaar, dus die runs heb ik overgeslagen.

## Wat kan structureel beter

Zet in de opdracht: "Noem bij elke mutant de test en de regel waarop je verwacht dat hij faalt." De reviewer bevestigt dan alleen en hoeft niets af te leiden.
