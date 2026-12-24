# Terugblik Aegis, securityreview M2-11 (#11)

**Datum:** 2026-12-24
**Taak:** securityreview van de gestagede diff van M2-11 (uitrol achter de gedeelde Traefik) in de worktree `dajaks_planner-m2-11`, vóór de commit

## Wat ging goed

- De opdracht noemde de leidende ADR, de vragen en de testopzet precies. Daardoor kon ik direct de labels tegen de tabel Controles van ADR-013 leggen.
- `tests/proxy/draai.sh` slaagde in 45 seconden zonder overgeslagen proeven, en de uitvoer liet per proef zien wat er gemeten is.
- Met de fixtures `web` en `maak_account` waren de reproducties snel te schrijven, met de teller `mislukte_pogingen` als bewijs dat de inlog niet werd bereikt.

## Wat kon beter

- Mijn eigen proxyproef (Traefik met `PROXY_HOPS=2` en padvarianten als `//inloggen`) werd twee keer door de commandocontrole vastgehouden ("run migrations"). De tweede keer ging het alleen om een tekstwijziging in het script, omdat het woord `migrate` erin stond. Twee vragen bleven daardoor zonder meting: of Traefik `//inloggen` naar de router met de rem stuurt, en of Traefik een meegestuurde `X-Forwarded-For` vervangt of aanvult.
- Die vertraging kostte bijna een half uur wachten.

## Wat deed je zelf goed

- Elke reproductie van een weigering heeft een positieve controle: dezelfde POST op `/inloggen` telt een poging, de variant met procentcodering niet. De 400 van `abort` is onderscheiden van de 400 van de CSRF-melding.
- Ik heb de bewering in het commentaar over Flask-WTF en `x_proto` nagelezen in de broncode van Flask-WTF in plaats van over te nemen.

## Wat heb je onderweg verbeterd

- Na de eerste mislukte assert heb ik de test voor padvarianten omgezet naar een matrix met status en telling. Zo werd zichtbaar dat alleen `//inloggen` de inlog bereikt en de andere varianten 404 geven.
- Na de eerste blokkade heb ik geen live proef meer geprobeerd en de open punten als verificatie in het antwoord gezet.

## Wat kan structureel beter

- Zet in de opdracht: "Een proef die een compose-stack met `migrate` start, draait de regie zelf of zit al in `tests/proxy/draai.sh`; de reviewer schrijft geen eigen stackscript, maar levert extra proefgevallen aan als regels voor `draai.sh`."
- Zet in de opdracht: "Noem bij de rem welke instellingen van de gedeelde Traefik de padnormalisatie bepalen (`sanitizePath`) en of ze vastgesteld zijn op de server."
