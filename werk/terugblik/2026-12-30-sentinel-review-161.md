# Terugblik Sentinel, review M4-03 (#161)

Datum: 2026-12-30. Taak: review vóór de commit van `integratie-wordpress` (correctheid, testdekking, compose, documentatie).

## Wat ging goed

De opdracht noemde de afwijkingen die de regie al overnam en wat geen bevinding is (`MAX_ACTIVITEITEN`). Dat scheelde discussie. De testopstelling draaide al op poort 8090, zodat de proef tegen een echte The Events Calendar direct kon.

## Wat kon beter

De mutantplugin met `__code__` werkt niet voor een methode met `super()` (vrije variabele `__class__`). Die mutant moest ik op een andere plek zetten. De M4-02-kant stond in een tweede werkmap; pas door die te lezen werd zichtbaar dat "platte tekst" aan beide kanten anders wordt uitgelegd.

## Wat deed ik zelf goed

27 mutanten in één lus, met de letterlijke tekst in een tabel in de plugin. De ene overlevende heb ik met een test in de scratchpad bevestigd. Het einde van het venster heb ik ook tegen de echte TEC getoetst (`end_date` neemt de hele dag mee), niet alleen tegen de nepbron.

## Wat heb ik onderweg verbeterd

De pytest-run in de scratchpad vond `integratie` niet; die heb ik opgelost met `PYTHONPATH` op de werkmap, zonder iets in de werkmap te zetten.

## Wat kan structureel beter

Zet in de opdracht: "Bouwen twee agents de twee kanten van één contract, geef de reviewer van de ene kant het pad naar de werkmap van de andere kant, en laat die de validatie van de ontvanger (tekens, null, uniek, grenzen) naast de uitvoer van de afzender leggen."
Zet in de opdracht voor de bouwer: "Een test voor 'A of B' laat A en B elk alleen voorkomen; een test waarin ze samenvallen bewijst geen van beide."
