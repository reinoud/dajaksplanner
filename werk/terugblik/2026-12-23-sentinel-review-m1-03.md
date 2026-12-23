# Terugblik Sentinel, review M1-03 (inloggen met wachtwoord en TOTP)

**Datum:** 2026-12-23
**Taak:** review van de gestagede diff van story M1-03 (issue #5) op dekking en werking.

## Wat ging goed

De opdracht noemde de werkmap, de testdatabase, wat bekend en bedoeld was en de verdeling met Aegis. Daardoor kon ik direct de suite draaien en de tests per criterium naast het issue leggen. De tests volgen de nummering van de criteria, wat de controle snel maakte.

## Wat kon beter

De opdracht vroeg te controleren of `documentatie/` is bijgewerkt, maar niet of wat erin staat al werkt. Dat de handleiding een herstelroute belooft die pas met M1-05 komt, vond ik pas bij het naast elkaar lezen van CLI en handleiding.

## Wat deed ik zelf goed

De Playwright-tests drie keer achter elkaar gedraaid om broosheid met de echte klok uit te sluiten, en het aantal verzamelde tests (142) naast het aantal geslaagde gelegd, zodat er geen stil overgeslagen test tussen zit.

## Wat heb ik onderweg verbeterd

Lint, lockcheck en suite in één script in de scratchpad gezet, zodat `.env` alleen in dat script wordt geladen en de waarde nergens verschijnt.

## Wat kan structureel beter

Zet in de opdracht: "Controleer bij documentatie of elke beschreven handeling met de huidige code werkt; een route die pas met een latere story komt, staat erbij als 'volgt met <story>'."
