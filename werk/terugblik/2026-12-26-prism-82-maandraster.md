# Terugblik Prism, #82 kalender als maandraster

Datum: 2026-12-26. Taak: de kalender als maandraster met een lijst per maand (#82).

## Wat ging goed
De opdracht was scherp: drie besluiten, bronvolgorde en een lijst met wat blijft. `laad` bleef ongewijzigd en de bestaande tests op `pl-kal__regel` bleven geldig doordat de lijstregels dezelfde klasse houden. Alle 1548 tests slagen, geen overgeslagen.

## Wat kon beter
Ik heb het raster niet in een browser bekeken (geen screenshot of contrastmeting). De kleuren komen uit tokens, maar de overlap van meerdere markeringen op één dag (vakantie met tocht en lang weekend) is alleen in CSS beredeneerd. De e2e-tests raken het raster niet: ze controleren de lijst.

## Wat deed je zelf goed
Het raster is een echte tabel met kolomkoppen en per dag verborgen tekst (`dj-sr-only`), zodat tochten en lange weekenden ook voor een schermlezer bestaan. De eerste weekdag komt uit lege cellen in Python (`Maand.weken`), dus geen inline style. Alle termen "lijst per week" zijn gezocht in docs, README, CHANGELOG, handleiding en backlog.

## Wat heb je onderweg verbeterd
Een slicefout in mijn eigen test (vier lege cellen plus de eerste dag zijn vijf plaatsen) en een mislukte `sed -i ''` (geen effect gehad, daarna python3 gebruikt).

## Wat kan structureel beter in de opdracht of de afspraken
Zet in de opdracht: bij een visuele wijziging hoort een screenshot op 360 en 1280 px en een contrastcontrole van de legenda als acceptatiebewijs, en laat de e2e een dag in het raster controleren (bijvoorbeeld de verborgen tekst van een tocht).

## Ronde 2 (review niet akkoord)
De pastelvlakken van vakantie, activiteit en op de site haalden geen 3:1 tegen de cel (WCAG 1.4.11), en een vlak verborg de andere markeringen. Nu heeft elke soort een eigen vorm in een tokenkleur: vakantie links, feestdag rechts, lang weekend boven en tocht onder als streep, activiteit als vol vlak met wit nummer, idee als stippelrand rond het vlak. Gemeten tegen wit: warning 5,54, danger 5,47, ink-muted 7,53, accent 7,92, success 6,73; wit op success 6,73 en op accent 7,92. De les: kies bij een kalender met meerdere markeringen per dag meteen een vorm per soort en meet de paren voor het bouwen. Regel voor de volgende opdracht: "Meet kleurparen met een script en bekijk screenshots op 360 en 1280 px voordat je oplevert."
