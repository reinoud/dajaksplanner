# Terugblik aegis, herreview herstel M3-02 (#90)

Datum: 2026-12-28. Taak: herreview van de hersteldiff `herstel90.diff` (MAX_CONTENT_LENGTH, logcontrole proxygeheim, chunked proef, kleine tekstpunten).

## Wat ging goed

De opdracht was klein en precies: vier vragen, een vaste omgeving, een vast pad voor de mutant. De mutant viel in één run op `tests/test_api.py:307`.

## Wat kon beter

Vraag 1 ging uit van de aanname dat `MAX_CONTENT_LENGTH` een chunked body met 413 weigert. In Werkzeug 3.1.9 klopt dat niet: `get_data()` kapt de body stil af op 2 MiB. Dat bleek pas uit een proef met een route die de body echt leest.

## Wat deed ik zelf goed

Ik toetste het gedrag naast de instelling, met een tijdelijke leesroute in mijn scratchpad, en las daarna de bron van `LimitedStream.readall`. Zo werd een vermoeden een bevestigde bevinding.

## Wat heb ik onderweg verbeterd

De mutantplugin vervangt alleen `registreer` en hangt de echte blueprint terug, zodat de routes van `app.api` blijven werken.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Een test die alleen een instelling controleert, telt pas als dekking wanneer een proef het gedrag van die instelling ook laat zien; vraag de reviewer om die proef in zijn scratchpad."
