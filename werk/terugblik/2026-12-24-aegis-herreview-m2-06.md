# Terugblik Aegis, herreview M2-06 (AEG-01, kolomrechten op vakantie en evenement)

Datum: 2026-12-24

## Wat ging goed

De opdracht noemde de hersteldiff los van de volledige diff, de fixtures en de omgeving. Daardoor kon ik direct beginnen met toetsen, zonder eerst te zoeken. De vier toetsvragen waren zo gesteld dat ik ze elk met één test kon beantwoorden.

## Wat kon beter

Bij vraag (c) stond "check-violation wordt een melding". Dat klopt alleen voor fouten die `_lees` vooraf afvangt. Een echte check-violation uit de database gaf vóór en na het herstel een 500. Het gedrag is gelijk gebleven, maar de vraag suggereerde iets anders.

## Wat deed ik zelf goed

Elke weigering kreeg een positieve controle. Dezelfde rol voegt met herkomst `hand` wel een rij in, en de route geeft 302 met `current_user` gelijk aan `planner_web`. De weigeringen komen dus echt van de rechten en de check. Bij (b) liet ik zien dat dezelfde verbinding terugkomt (`pool.checkedin() == 1`), zodat de controle op de rol niet toevallig slaagt op een verse verbinding.

## Wat heb ik onderweg verbeterd

Eerst wilde ik de migratiemodule patchen voor de mutant. Alembic laadt die module bij elke upgrade opnieuw, dus dat zou niet werken. Ik heb daarom `alembic.op.execute` in een plugin vervangen. Dat bleef binnen "alleen de functie vervangen".

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Formuleer een verwacht gedrag als vraag ('gaat X naar 422 of naar 500, zoals vóór de wijziging?') en niet als stelling, zodat de reviewer het huidige gedrag meet in plaats van het te bevestigen."
