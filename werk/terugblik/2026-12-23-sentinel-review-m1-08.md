# Terugblik Sentinel, review M1-08 technisch log en status

Datum: 2026-12-23. Taak: review van de gestagede diff voor M1-08 (issue #10) en de volledige suite.

## Wat ging goed
De brief noemde het script voor de suite, de fixtures en de besluiten die vaststonden. Daardoor hoefde ik niets opnieuw te kiezen en kon ik direct toetsen. De suite liep in een eigen testdatabase: 188 geslaagd, 0 mislukt, 0 overgeslagen, ruff schoon.

## Wat kon beter
Het pad van de 503 en de melding "database niet bereikbaar" had geen test. Dat zag ik pas bij het nalopen van de afwijkingen van de bouwer. Een lijst van de takken die de bouwer zelf toevoegde, met de test per tak, had dat sneller zichtbaar gemaakt.

## Wat deed je zelf goed
Ik heb met een reproductie aangetoond dat `web_rol` echt als `planner_web` draait (`SELECT current_user` geeft `planner_web`). Daarna heb ik het recht op `taakrun` ingetrokken: `/status.json` gaf toen 503. De statustest valt dus om zonder de migratie. Zo is de rechtentest getoetst en niet alleen gelezen.

## Wat heb je onderweg verbeterd
Ik heb de suite op de achtergrond gestart terwijl ik de ADR's en de documentatie las. Grenswaarden voor de paginering heb ik in de reproductie meegenomen; zo vond ik de 500 bij een paginanummer boven de grens van bigint.

## Wat kan structureel beter in de opdracht of de afspraken
- Zet in de opdracht: "Noem per nieuwe fouttak (except, 503, lege staat) de test die hem raakt; een tak zonder test meldt de bouwer als restpunt."
- Zet in de opdracht: "Een getal uit de query begrens je vóór het naar de database gaat; test met een waarde boven 2^63."
- Zet in de opdracht: "Gaat een bestaande instelling naar een extra dienst, werk dan ADR-009 en de beheerdocumentatie van die instelling in dezelfde ronde bij."
