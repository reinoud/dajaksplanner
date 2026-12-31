# Terugblik aegis, herreview #206 en #207

**Datum:** 2026-12-31
**Taak:** security-herreview vóór de commit van branch `fix/206-207-concepten`, na het herstel van AEG-01 (elke `POST` telt)
**Oordeel:** akkoord

## Wat ging goed

De opdracht gaf het gewenste gedrag als lijst van gevallen, met per geval wat de teller doet. Daardoor kon ik elk geval direct omzetten in een test met de nep-WordPress, zonder eerst de bedoeling te raden. Het herstel is klein: de teller loopt vlak vóór de `POST` en `_nog_open` kijkt alleen nog. De 239 tests in `tests/test_integratie_concepten.py` slagen, 0 overgeslagen. De aangepaste reproductie (46 tests) slaagt ook: 11 antwoorden van de site maal 3 soorten mislukte melding, plus uitzonderingen na het versturen. Overal blijft het bij precies 3 `POST`'s.

## Wat kon beter

De vraag of de `pop` na een 200-melding de teller te vroeg leegmaakt, hangt af van de API en niet van de container. Ik moest `app/api/site.py` en `app/domein/concepten.py` lezen om vast te stellen dat 200 alleen komt als een open opdracht is gesloten (anders 404), en dat alleen een beheerder een opdracht heropent. In de opdracht stond dat contract niet. Met een verwijzing naar de API-test `test_een_opdracht_die_niet_open_is_geeft_404_en_verandert_niets` was die stap korter geweest.

## Wat deed ik zelf goed

Ik heb de reproductie omgebouwd zodat ze het nieuwe gedrag meet, met twee positieve controles: met een werkende zoekstap blijft het bij 1 `POST`, en met `MAX_POGINGEN` op 99 geeft dezelfde opstelling 8 `POST`'s. De reproductie valt om op het oude gedrag (22 van 46 tests) en op een teller die pas na het antwoord loopt (9 van 46). Het grensgeval van een planner die 200 geeft en de opdracht open laat, heb ik ook gemeten: dan volgt elke ronde een `POST`. De echte API doet dat niet, en een bestaande test bewaakt dat. Van 14 mutanten vallen er 13 om op de tests van het project. De overlevende (`pop` ook bij 404) is gelijkwaardig, want een opdracht die 404 geeft, staat de volgende ronde niet meer in de lijst.

## Wat heb ik onderweg verbeterd

Mijn eerste geheugentest gaf een grootste teller van 1, omdat de ronde stopt na de eerste opdracht zonder `gelukt`. Dat toetste de grens dus niet. Ik heb hem vervangen door een reeks waarin elke ronde een nieuwe opdracht vooraan staat en de 99 vorige erachter. Dan groeit de teller tot 100 en niet verder, en bevat hij alleen ids uit de lijst. Het wachtwoord van de testdatabase lees ik nu met een script in de scratchpad dat niets toont, in plaats van met `grep` zoals in de vorige review.

## Wat kan structureel beter

Een grens in de container hangt vaak af van een contract van de planner (hier: 200 betekent gesloten). Regel voor de volgende opdracht:

"Zet in de opdracht: steunt een grens of teller in de container op een antwoord van de planner, noem dan het contract van dat antwoord en de test in de API-suite die het bewaakt (bestand en testnaam)."
