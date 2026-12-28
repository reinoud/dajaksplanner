# Terugblik: bedrock, kleine bugs (#58, #38, #61, #62)

Datum: 2026-12-28. Taak: vier bugfixes in branch `fix/m3-kleine-bugs`.

## Wat ging goed
- De issues en de briefing waren eenduidig; het besluit voor #61 stond in het issue en de backlog.
- Alle `db.session.get` met een id uit verzoek of sessie bleken al begrensd, behalve `hervat`.
- Eén mutant per issue faalde direct op de bedoelde test.

## Wat kon beter
- De eerste versie van de test voor #38 telde de logregel van de fixture-beheerder mee en faalde daarop.
- Het draaien van de volledige suite duurt ruim 5 minuten; ik wachtte tot het eind.

## Wat deed je zelf goed
- Een echte botsing op de unieke index via een `before_flush`-listener met een tweede verbinding, zonder mock van `flush`.
- Beide kanten van de verloopgrens van de vergrendeling getest (een seconde ervoor en erop).

## Wat heb je onderweg verbeterd
- De assert van de #38-test volgt nu het bestaande patroon (`len(regels(...)) == 1`, alleen de uitnodiging van Bram).
- Het try-blok in `uitnodigen` omvat nu flush, code, log en commit, zodat elke botsing dezelfde rollback en melding krijgt.

## Wat kan structureel beter in de opdracht
- Zet in de opdracht: bij een test die een databasebotsing eist, noem de bestaande `before_flush`-aanpak of zeg dat een tweede verbinding in een listener mag.

## Ronde 2 (herstel na review)
Sentinel miste de uitleg op het scherm bij #61, een onjuiste tekst over de vergrendeling (ook een foute TOTP-code telt, een passkey werkt nog) en zwakke tests (`"Actief" in lijst` slaagde altijd, een listener bleef hangen). Ik toets nu de status per rij en haal de listener in een `finally` weg. Les: lees bij een besluit met "tonen en uitleggen" het besluit letterlijk en dek elk onderdeel (scherm, handleiding) met een eigen test; controleer een documentatiezin over inloggen tegen alle inlogroutes (wachtwoord, TOTP, passkey).
