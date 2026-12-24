# Terugblik Aegis: herreview van de hersteldiff na M2-11 (#11)

Datum: 2026-12-24. Taak: securityreview van de gestagede hersteldiff op `fix/11-herstel`, met `tests/proxy/draai.sh` en eigen reproducties.

## Wat ging goed

De opdracht noemde de zes herstelpunten met het gewenste gedrag en de vragen per punt. Daardoor kon ik elke vraag direct met een proef beantwoorden. De fixtures `web`, `maak_account` en `klok` en de helper `csrf` maakten een reproductie met een geldig CSRF-token en een telling van `mislukte_pogingen` in een paar regels mogelijk. `draai.sh` slaagde in 49 seconden en controleert al dat een 429 de koppen en `Retry-After` draagt.

## Wat kon beter

Mijn eerste run van `draai.sh` faalde: de scratchpadmap bestond nog niet en de omleiding naar het log mislukte. De positieve controle (juiste inlog na een geweigerde `//inloggen`) gaf eerst 401, omdat `maak_account` de TOTP-code van dat moment al gebruikt. De klok moest eerst vooruit.

## Wat deed je zelf goed

Ik heb eerst een positieve controle gemaakt: een fout wachtwoord op `/inloggen` telt één poging, en een juiste inlog op `/inloggen` geeft 302 met hetzelfde token. Pas daarna heb ik vastgesteld dat `//inloggen`, `/x//inloggen` en `///inloggen` 400 geven zonder telling en zonder sessie. De 400 komt dus van de controle op het pad en niet van CSRF. Ik heb ook getoond dat Werkzeug `//inloggen` zonder de controle gewoon als inlogpagina bedient (200). De controle is daarmee de rem zelf als `sanitizePath` uit staat.

## Wat heb je onderweg verbeterd

Ik heb de waiverstap uit `images.yml` op zeventien randgevallen gedraaid (CRLF, tabs, `exp:` midden in een regel, commentaar, alleen CR, een lege regel met spaties) in plaats van de regex alleen te lezen. Elke regel zonder geldige einddatum faalt; alle afwijkingen vallen aan de veilige kant.

## Wat kan structureel beter

Zet in de opdracht: "Maak de scratchpadmap aan vóór de agent start, of laat de agent als eerste stap `mkdir -p <scratchpad>` draaien."

Zet in de opdracht: "Wie na `maak_account` inlogt, schuift eerst de klok 30 seconden of meer vooruit; de TOTP-code van het instellen is al gebruikt."

Zet in de opdracht: "Werkt een herstel een controle uit de tabel Controles van ADR-013 bij, pas dan in dezelfde commit de rij in de ADR aan."
