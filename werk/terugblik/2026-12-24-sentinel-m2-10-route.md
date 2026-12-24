# Terugblik Sentinel, M2-10 route voor inloggen en rechten

Datum: 2026-12-24. Taak: checklist en route in `documentatie/beheer/beoordeling-inloggen-en-rechten.md` schrijven (#31).

## Wat ging goed

- De opdracht noemde de bronvolgorde (ADR, backlog, issue), de omgeving, de testdatabase en de fixtures. Daardoor kon ik zonder vragen beginnen.
- De bestaande suite dekt vrijwel elke stap. Ik draaide 510 tests uit de relevante bestanden (0 overgeslagen) en kon bijna overal naar een test verwijzen.
- Het woordbudget en de telling met `wc -w` waren duidelijk.

## Wat kon beter

- Het budget van 1800 woorden telde tabeltekens mee, ongeveer 300 woorden aan `|`. Ik schreef eerst 2025 woorden en moest vier rondes schrappen.
- De opdracht zei niet hoe de tijdsduur van de route meetelt. De recente-inlogstappen vragen twee keer 10 minuten wachten. Ik heb dat in de route opgelost met een verwijzing naar H, zonder te weten of de stakeholder dat wil.
- Voor de TOTP_SLEUTEL-stap moet de stakeholder `.env` van de dev-stack wijzigen. De opdracht zei niet of dat mag. Ik heb het als stap met waarschuwing opgenomen.

## Wat deed je zelf goed

- Elke stap getoetst aan de code: melding, endpoint, veldnamen en knoptekst uit de templates, CLI-commando uit `app/cli.py`.
- Zeven reproducties voor stappen zonder test, in een eigen testdatabase. De dev-database is niet aangeraakt.
- Verschillen niet in de route gezet als verwachting die niet uitkomt, maar in het antwoord gemeld.

## Wat heb je onderweg verbeterd

- Rechten per rol eerst als één blok gezet, daarna de volgorde van E en F omgedraaid: het pad `/activiteiten/<id>` bestaat pas na de activiteit van Wies.
- Passkey en vergrendeling samen (een passkey werkt tijdens de wachtwoordvergrendeling) staat niet als stap: dat vraagt een account met beide methodes en is door een test gedekt.
- Verwijzingen naar stapnummers na het schrappen van rijen opnieuw nagelopen.

## Wat kan structureel beter

- Zet in de opdracht: "Tabeltekens (`|`) tellen mee in `wc -w`; reken op ongeveer 5 woorden per tabelrij."
- Zet in de opdracht: "Zeg of de route `.env` van de dev-stack mag wijzigen en hoe lang de stakeholder erover mag doen (wachtstappen)."
- Zet in de opdracht: "Draai de bestaande suite voor de geraakte bestanden zelf; zeg welke bestanden en dat e2e-tests niet meetellen."
