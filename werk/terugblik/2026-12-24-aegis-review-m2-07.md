# Terugblik Aegis: securityreview M2-07 (#34)

Datum: 2026-12-24. Taak: securityreview van de gestagede wijziging voor vaste activiteiten en de taak `ideeen`.

## Wat ging goed

De opdracht noemde de toetsingsgrond in volgorde van gewicht, de vragen en de omgeving. Daardoor kon ik direct gericht lezen en testen. De bestaande fixtures (`web_rol`, `worker`, `eigenaar`) maakten reproducties als de echte databaserol eenvoudig.

## Wat kon beter

Mijn eerste reproductie van de foutpaden accepteerde 302 of 422. Pas bij een strikte 422-eis zag ik welke invoer echt werd geweigerd; één geval (training zonder variant en tijden) bleek terecht geldig.

## Wat deed ik zelf goed

Bij de rolcontrole eerst de positieve controle: Wies slaagt met hetzelfde formulier, daarna krijgt Kees 403, en de rijen en ideeën zijn onveranderd. De downgrade heb ik getoetst op `information_schema.role_table_grants` (16 toekenningen voor, 0 na) in plaats van alleen op een foutmelding.

## Wat heb ik onderweg verbeterd

De foutpadtest aangescherpt van "geen 500" naar "precies 422", zodat een stil geaccepteerde ongeldige invoer ook opvalt.

## Wat kan structureel beter

Zet in de opdracht: "Een reproductie van foutpaden eist de precieze verwachte status (422, 404, 409), niet alleen de afwezigheid van een 500."
