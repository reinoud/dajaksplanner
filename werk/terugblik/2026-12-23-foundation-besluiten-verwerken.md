# Terugblik foundation: besluiten van 2026-12-23 verwerken

**Datum:** 2026-12-23
**Taak:** acht besluiten van de stakeholder verwerken in de ADR's van de planner, met een nieuwe ADR-017 voor de externe kalenderbronnen.

## Wat ging goed

De besluiten waren concreet, met de uitkomst van de aanroepen erbij (velden, UTC-tijden, 404 na 2029-2030). Daardoor hoefde ik de rijksoverheid niet zelf aan te roepen. Eén GET op de categorieën van Uit Dordrecht was genoeg om de slug te kiezen.

## Wat kon beter

De opdracht noemde de README als te wijzigen document met versie v1.1.0, maar de README had geen versie en geen wijzigingslog. Ik heb ze toegevoegd. Open vraag 2 van ADR-012 steunt op "wekelijkse tochten op de site", terwijl besluit 4 de wekelijkse tochten als instelling in de planner legt; dat raakte de opdracht niet en staat nu als open vraag in het antwoord.

## Wat deed ik zelf goed

Elke vervanging liep via een script dat eist dat de oude tekst precies één keer voorkomt, dus geen stille misser. Ik telde voor en na met een kopie in de scratchpad. Bij de 30-dagenregel zag ik dat "een tweede opdracht bestaat niet" botst met opnieuw versturen; de oplossing hergebruikt de opdracht met hetzelfde kenmerk, zodat er ook geen dubbel concept ontstaat.

## Wat heb ik onderweg verbeterd

Bij het zoeken naar oude termen vond ik drie plekken met "de integratiecontainer" in het enkelvoud (ADR-009, ADR-013) en het WordPress-wachtwoord dat "de integratiecontainer" krijgt; dat laatste noemt nu `integratie-wordpress` bij naam, omdat er drie containers zijn.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Noem per te wijzigen document of het al een versie en wijzigingslog heeft; zo niet, zeg of het agent ze toevoegt."

Zet in de opdracht: "Noem ook de overlay (`docs/PROJECT-OVERLAY.md`) als die door een besluit verouderd raakt, en zeg wie hem bijwerkt."
