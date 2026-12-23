# Terugblik Aegis, security-review M1-04

Datum: 2026-12-23. Taak: security-review van de gestagede wijziging voor M1-04 "Rollen en standaard geweigerd" (issue 6). Oordeel: akkoord.

## Wat ging goed

De opdracht noemde de toetsvragen concreet: endpoint None, HEAD en OPTIONS, statische bestanden, open endpoints, volgorde ten opzichte van CSRF, rol in de cookie, seed in productie. Daardoor was de review in een paar stappen af. Het ontwerpcommentaar in het issue maakte duidelijk welke keuzes bewust waren, zoals 404 voor een onbekend pad.

## Wat kon beter

De opdracht noemde de fixtures en de hulpfuncties in `tests/hulp.py` niet. Ik moest `tests/conftest.py` lezen om een reproductie te schrijven. Dat kostte één extra stap.

## Wat deed ik zelf goed

Elke bewering over gedrag staat op een regel code of op een reproductie in de scratchpad (vier tests, alle groen): een kijker krijgt 405 op een bestaande route met een verkeerde methode, 400 bij een POST zonder token, een anonieme HEAD en OPTIONS gaan naar inloggen, en de 403-pagina toont geen inhoud van de route. Ik heb de volledige suite niet gedraaid, zoals gevraagd.

## Wat heb ik onderweg zelf verbeterd

Ik wilde eerst de volgorde van CSRF en rolcontrole alleen uit `app/__init__.py` afleiden. Daarna heb ik die met een reproductie bevestigd, omdat een 400 een 403 kan maskeren en de test dan vals kan slagen. De test in de diff stuurt een geldig token mee en eist exact 403, dus dat risico is afgedekt.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Reproducties gebruiken de fixtures `web`, `maak_account` en `klok` uit `tests/conftest.py` en `log_in` en `csrf` uit `tests/hulp.py`."
