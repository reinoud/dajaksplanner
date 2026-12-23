# Terugblik Sentinel, review M1-07 (worker en opschoning)

**Datum:** 2026-12-23
**Taak:** review van de gestagede wijziging voor issue #9, criteria 1 tot en met 6.

## Wat ging goed

De opdracht noemde contract, ADR's, testdatabase en wat bekend en bedoeld was (migratieketen 0003/0004). Daardoor ging de tijd naar toetsen en niet naar uitzoeken. De suite draaide in één keer: ruff schoon, 80 geslaagd, 0 mislukt, 0 overgeslagen.

## Wat kon beter

Mijn reproductie van de downgrade kostte drie pogingen: de conftest van `tests/` laden vanuit de scratchpad vraagt `PYTHONPATH=.:tests` en `-p conftest`. En `sed -i ''` werkte hier niet, omdat in deze shell GNU sed voorgaat; python3 wel.

## Wat deed ik zelf goed

Ik controleerde de rechten na een downgrade met een eigen test in de scratchpad, in plaats van aan te nemen dat er kolomrechten achterblijven. Die bleken weg (`pg_attribute.attacl` leeg), dus geen bevinding waar er geen is.

## Wat heb ik onderweg verbeterd

Eerste meting via `information_schema.column_privileges` gaf een lege lijst die ook "niet zichtbaar" kon betekenen. Ik heb een controle bij head toegevoegd (rechten wel aanwezig) en daarna direct `pg_attribute` gelezen.

## Wat kan structureel beter

Zet in de opdracht: "Reproducties buiten `tests/` draaien met `uv run env PYTHONPATH=.:tests pytest -p conftest <bestand>`; tekstwijzigingen met python3, want `sed -i ''` werkt niet in deze shell."
