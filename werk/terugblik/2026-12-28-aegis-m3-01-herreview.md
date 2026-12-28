# Terugblik Aegis, herreview herstel M3-01 (whitelist ::ffff:0:0/96)

Datum: 2026-12-28. Taak: herreview van de gestagede diff in `feature/89-robottokens` (herstel `_netwerk` in `app/domein/tokens.py`). Oordeel: akkoord.

## Wat ging goed

De opdracht was klein en precies: één diff, de vragen per punt, de omgeving en de testopdracht stonden erin. De diff was in drie aanroepen te toetsen.

## Wat kon beter

De opdracht vroeg of andere IPv6-vormen met IPv4 relevant zijn, maar noemde niet hoe het clientadres de app bereikt (dual-stack socket of alleen IPv4). Dat moest ik afleiden uit `controleer` en de vergelijking in Python.

## Wat deed je zelf goed

Mutant via een pytest-plugin in de scratchpad die alleen de nieuwe `if` uit de broncode haalt, zonder het werkbestand te raken. Positieve controle: de bestaande tests voor `2001:db8::/32` en `::1` slagen nog.

## Wat heb je onderweg verbeterd

Vastgesteld dat `in` bij verschillende IP-versies `False` geeft. Het lek speelt dus alleen als de server IPv4-clients als `::ffff:a.b.c.d` ziet; het herstel sluit dat af, ongeacht de socket.

## Wat kan structureel beter

Zet in de opdracht: noem bij een review van IP-filtering in welke vorm het clientadres binnenkomt (IPv4, IPv6 of IPv4-mapped via een dual-stack socket) en waar dat in de code of de configuratie staat.
