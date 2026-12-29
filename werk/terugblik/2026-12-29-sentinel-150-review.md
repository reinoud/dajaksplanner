# Terugblik Sentinel, review #150 (basisletter)

Datum: 2026-12-29
Taak: review van de gestagede wijziging voor issue #150, branch `fix/150-lettertype`.

## Wat ging goed

De opdracht noemde de werkmap, de vergelijkingsmap (`main`), de testdatabase en de manier om `.env` te laden. Daardoor kon ik dezelfde renderscript tegen beide werkmappen draaien en per element de berekende letter vergelijken: 3522 tekstelementen op 13 pagina's, op 360 en 1280 px.

## Wat kon beter

Mijn eerste run faalde: de fixture `klok` zet de tijd vast, en zonder `totp_op_de_klok` klopt de TOTP-stap van `stel_in` niet. Dat staat in `tests/e2e/screenshots_readme.py`, maar niet in de opdracht. Een paar paden in mijn lijst gaven 404 (`/accounts`, `/tochten`, `/ik`), omdat ik de prefixen van de blueprints niet had opgezocht.

## Wat deed ik zelf goed

Ik heb niet alleen de genoemde componenten met `getComputedStyle` getoetst, maar alle tekstelementen vóór en na vergeleken op familie, grootte, gewicht en regelhoogte. Zo is aangetoond dat alleen elementen zonder klasse veranderen (Times naar PT Sans of Rubik) en dat geen component iets verliest.

## Wat heb ik onderweg verbeterd

Na de mislukte eerste run heb ik `totp_op_de_klok` en `vaste_status` uit het screenshotscript hergebruikt in plaats van een eigen klok te bouwen.

## Wat kan structureel beter

Zet in de opdracht: "Een renderscript met de fixture `klok` gebruikt ook `totp_op_de_klok` uit `tests/e2e/screenshots_readme.py`, anders faalt het inloggen."
