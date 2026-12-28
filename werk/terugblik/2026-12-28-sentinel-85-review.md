# Terugblik sentinel, review #85 (testdatabase, valse W1/W6)

Datum: 2026-12-28. Taak: review van de gestagede wijziging in `tests/test_activiteiten.py` op branch `fix/85-testdatabase`.

## Wat ging goed
De opdracht noemde de bron van de oorzaak, de database, de draaiopdracht en de drie vragen apart. Daardoor kon ik de kern (CSRF-token) los toetsen met de echte `generate_csrf` en de mutanten gericht kiezen. De telling (1,22 procent op 20.000 tokens, alle treffers in het handtekeningdeel) bevestigt de 1,07 procent van de bouwer.

## Wat kon beter
Mijn eerste mutantrun gaf vals groen: ik verving de module in `sys.modules` nadat de app hem al had geïmporteerd, zodat `from ... import` het origineel vasthield. Pas een import-hook vóór het laden van `app` paste de mutant echt toe. Een script `token.py` in de scratchpad botste met de stdlib-module `token`.

## Wat deed ik zelf goed
Ik wijzigde niets in de worktree: de mutant liep via een import-hook uit de scratchpad. Ik zag dat de eerste mutantrun groen was en vertrouwde dat niet. Ik toetste beide uitsluitingen (vakantie en evenement) apart.

## Wat heb ik onderweg verbeterd
De import-hook bevat een assert dat `app` nog niet geladen is, zodat een te late hook niet stil groen geeft. Het script kreeg een naam die niet met de stdlib botst.

## Wat kan structureel beter
Zet in de opdracht: "Een mutant die de testmap niet raakt, laad je met een import-hook vóór `app` wordt geïmporteerd; een mutant die groen blijft, controleer je eerst op toepassing voordat je hem als gevangen of gemist rapporteert."
Zet in de opdracht: "Geef scripts in de scratchpad geen naam van een stdlib-module (`token`, `code`, `test`), en draai ze met `python -I`."
