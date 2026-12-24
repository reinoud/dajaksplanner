# Terugblik Aegis, security-review M2-03 (#22)

Datum: 2026-12-24
Taak: security-review van de gestagede wijziging voor opnieuw uitnodigen zonder rolwijziging.

## Wat ging goed

De opdracht noemde de leidende bron (ADR-015 v1.3.0), de randgevallen en de testopdracht met een eigen database. Daardoor kon ik binnen een paar stappen alle plekken vinden die een rol zetten: er zijn er twee, en alleen `rol_wijzigen` wijzigt een bestaande rol.

## Wat kon beter

Mijn eerste reproductie gebruikte een verkeerde kolomnaam voor het log (`gebeurtenis` in plaats van `actie`). Dat kostte een extra run.

## Wat deed ik zelf goed

Ik heb de reproducties met een positieve controle geschreven: de eerste uitnodiging slaagt aantoonbaar, en daarna toets ik de rol in de database en het ontbreken van `gebruiker.rol_gewijzigd`, niet alleen de status 422.

## Wat heb ik onderweg verbeterd

`sed -i ''` faalde in deze shell (een GNU-sed in het pad). Ik ben overgestapt op een python3-regel, zoals de afspraken voor macOS voorschrijven.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Noem bij een reproductie de kolomnamen van het log (`Logregel.actie`) of verwijs naar de helper `regels()` in `tests/test_gebruikers.py`."
