# Terugblik Aegis, herreview M3-05 (#92)

Datum: 2026-12-28
Taak: herreview van het herstel van AEG-05-01, het inkorten van namen en de README van de testopstelling.

## Wat ging goed

De opdracht noemde precies de drie herstelpunten en de vragen die ertoe deden (stopsignaal, tekst in de log, halve surrogate). Daardoor was de proef in één bestand te schrijven en in één run af.

## Wat kon beter

De opdracht vroeg de oude proef te herhalen, maar die stond nog op het oude gedrag (verwacht een `OverflowError`). Ik heb hem herschreven in plaats van hergebruikt. Geen probleem, wel een paar minuten.

## Wat deed ik zelf goed

Ik heb het vangnet getoetst langs beide kanten: een onbekende fout geeft `lezen-mislukt` zonder brontekst in de log, voor beide bronnen, en `KeyboardInterrupt` en `SystemExit` gaan er wel doorheen. Voor het inkorten heb ik naast de parser ook de controle in de API gelezen (`isprintable`, lengte 1 tot 100), want die is de echte grens.

## Wat heb ik onderweg verbeterd

Geen database gebruikt: de proef raakt alleen de integratiecode, dus de testdatabase uit de opdracht was niet nodig.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Bij een herreview: de oude proef toetst het oude gedrag; pas de verwachting aan het herstel aan in plaats van hem ongewijzigd te herhalen."
