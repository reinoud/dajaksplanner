# Terugblik Sentinel, review M2-04 (TOTP-melding op /status, #19)

Datum: 2026-12-24. Taak: review van de gestagede diff op branch `fix/19-totp-melding`.

## Wat ging goed
De opdracht noemde diff, criteria, omgeving en testdatabase. Suite en mutatietests liepen in één ronde: 1143 geslaagd, 0 mislukt, 0 overgeslagen; vijf mutanten, alle vijf gedood.

## Wat kon beter
De opdracht vroeg de beheerdocumentatie te toetsen "met de code", maar noemde alleen `status.py`, `beheer.py` en het inloggen als context. De fout in het herstelvoorschrift kwam pas boven door `uitnodigen` en `installatie.md` erbij te lezen.

## Wat deed ik zelf goed
De mutatieplugin vervangt de naam ook in `app.beheer`, omdat die `lees_status` direct importeert; anders had de route de mutant niet gezien.

## Wat heb ik onderweg verbeterd
Een extra mutant toegevoegd die namen in de waarschuwing zet, om het criterium "zonder naam" echt te toetsen, niet alleen de telling.

## Structureel in de opdracht
Zet in de opdracht: "Toets een herstelinstructie in de documentatie tegen de functie die de stap uitvoert en tegen de bestaande beheerdocumentatie (`documentatie/beheer/installatie.md`)."
