# Terugblik: proef met de draaiende container

Datum: 2026-12-31. Taak: concepten maken via de draaiende container en de echte API (M4-06, M4-07). Agent: Bedrock.

## Wat ging goed

De opzet in de opdracht was volledig: de leidende ADR, de handleidingen en de eerdere proef stonden erbij. De dev-stack, het token en het wachtwoord waren in een paar scripts klaar. Alle vijf controles gaven een duidelijk bewijs.

## Wat kon beter

De verwachting bij controle 4 (`mislukt` met `site_geweigerd` bij een fout wachtwoord) klopte niet met ADR-012: een 401 bij het zoeken meldt niets. Ik ontdekte dat pas na de run. Een tweede mislukking (`mislukt` door een onbekende locatie) bestond ook niet: de planner laat onbekende keuzes weg.

## Wat deed je zelf goed

Ik heb de afwijking gemeld in plaats van het gedrag passend te maken, en daarna een eerlijk alternatief getoond: heropenen van een `onzeker` opdracht vindt het bestaande concept. Geheimen controleerde ik met een script dat de waarde nooit toont.

## Wat heb je onderweg verbeterd

Er was geen beheerderslogin zonder passkey of authenticator. Ik gebruikte de testclient in de `web`-container met een sessie op Bram, zodat de echte routes en het CSRF-token meededen. De scripts staan in mijn scratchpad.

## Wat kan structureel beter in de opdracht

Laat de regie bij elke verwachte uitkomst de ADR-regel noemen waarop ze rust. Vermeld ook hoe een beheerder in te loggen is voor een UI-controle.

## Als regel die de regie letterlijk kan overnemen

Zet in de opdracht: bij elke verwachte uitkomst staat de ADR-regel erbij; botst de proef met de ADR, dan meldt de agent dat en past hij niets aan.
