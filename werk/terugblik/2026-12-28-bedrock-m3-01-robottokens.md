# Terugblik Bedrock, M3-01 robottokens (#89)

Datum: 2026-12-28. Taak: tabel, CLI, scherm `/tokens`, intrekken en statuswaarschuwing voor robottokens.

## Wat ging goed

- De brief noemde per onderdeel wat al gebouwd was (recente inlog, status, log, rollen) en wat niet (API, `planner_api`). Daardoor bouwde ik geen route die M3-02 hoort te leveren.
- Het patroon van Profiel (`wacht_op_inlog` met een eigen `terug`) gaf het intrekken met recente inlog zonder aanpassing aan `app/gebruikers.py`.
- De volledige suite slaagde in één keer: 1639 geslaagd, 0 mislukt, 0 overgeslagen.

## Wat kon beter

- De brief schreef voor: `planner_web` geen INSERT, aanmaken via de CLI als eigenaar. ADR-005 zegt dat de CLI in `web` draait, en `web` verbindt als `planner_web`. Beide tegelijk kan niet. Ik heb INSERT gegeven en dat gemeld; de brief had het vooraf moeten uitzoeken.
- `KOPPELNET` stond in ADR-009 als instelling maar bestond niet in `app/config.py` of de compose. De brief noemde dat niet; het kostte een extra wijziging in config, beide compose-bestanden, `.env.example` en `installatie.md`.
- De statusroute (`app/beheer.py`) leest de echte klok, de tests de vaste klok. Een routetest op een waarschuwing met een datum moest `lees_status` patchen.

## Wat deed je zelf goed

- Elke weigering uit criterium 3 en elke grens (1095 en 1096 dagen, /8 en /7, /32 en /31 voor IPv6, 31 dagen en 31 dagen plus een seconde) kreeg een eigen testgeval.
- Een id boven 2^31 en 2^63 in het intrekpad geeft 422 en geen 500 (domeinfunctie begrenst vóór de query).
- Intrekken is één `UPDATE ... RETURNING` met `ingetrokken_op IS NULL`: twee beheerders tegelijk geven één logregel.
- Een naam met `_` botst niet via LIKE met een andere naam (vergelijking op `lower()`, geen `ilike`).

## Wat heb je onderweg verbeterd

- Mijn eerste versie gebruikte `ilike` voor de naamcontrole; `_` is daar een jokerteken. Vervangen door `lower(naam) = lower(:naam)` en een test.
- De database eist `verloopt_op > aangemaakt_op`. Mijn statustests zetten `verloopt_op` in het verleden en faalden; de testhulp zet nu ook `aangemaakt_op` vroeger.
- Een schermtest ging mis omdat de klok 366 dagen vooruit de sessie liet verlopen; de test logt daarna opnieuw in.

## Wat kan structureel beter in de opdracht of de afspraken

Regels die de regie letterlijk in een volgende opdracht kan zetten:

- Zet in de opdracht: "Een CLI-opdracht in `web` verbindt als `planner_web`; zeg welke rechten die rol daarvoor krijgt, of dat de opdracht een andere `DATABASE_URL` mag gebruiken."
- Zet in de opdracht: "Noem per instelling uit een ADR of ze al in `app/config.py` en de compose staat; zo niet, dan hoort de wijziging in config, compose, `.env.example` en `installatie.md` bij de story."
- Zet in de briefingchecklist: "De statusroute leest de echte klok; een routetest met een datum patcht `app.beheer.lees_status` (zoals `tests/test_tokens.py`)."
- Zet in de briefingchecklist: "Een nieuwe tabel met een CHECK op tijdstippen: een test die een datum in het verleden zet, zet ook de beginkolom vroeger."
