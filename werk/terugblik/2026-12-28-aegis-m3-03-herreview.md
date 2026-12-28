# Terugblik aegis, herreview M3-03 (#91)

Datum: 2026-12-28. Taak: herreview van de beveiliging van M3-03, herstel van AEG-01 tot en met AEG-04 en AEG-06.

## Wat ging goed

De opdracht noemde per punt de functie en de vraag die ertoe deed. De oude proeven stonden nog in de scratchpad; met een korte `TIMEOUT` waren ze in seconden opnieuw te draaien.

## Wat kon beter

De eerste review had zijn bevindingen niet met de code AEG-0x in de terugblik of in het issue gezet. Daardoor moest ik de punten uit de opdracht van de regie halen.

## Wat deed ik zelf goed

Ik heb naast de oude proeven ook een TLS-handdruk getest die druppelt, en de AST-scan gevoed met zeven vormen in plaats van de vijf uit de opdracht. Zo kwamen `flask.request.data` en `request.input_stream` als gemiste vormen naar boven.

## Wat heb ik onderweg verbeterd

De proef met het token vangt nu ook stdout en stderr en zet de log op DEBUG, zodat een `print` of een logregel van een bibliotheek ook zou opvallen.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een review noemt elke bevinding met zijn code (AEG-0x) in de terugblik of in het issue, zodat een herreview ze kan terugvinden."
