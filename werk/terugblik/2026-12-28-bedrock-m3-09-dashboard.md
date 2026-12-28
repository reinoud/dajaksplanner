# Terugblik Bedrock, M3-09 Dashboard (#96)

Datum: 2026-12-28. Taak: dashboard als startpagina bouwen.

## Wat ging goed
- De opdracht was concreet: ADR-alinea, besluiten en testklok stonden erin. Alles bestond al (kalenderregels, waarschuwingen, sjabloondeel), dus de bouw is klein: een domeinmodule, een route-aanpassing en één sjabloon.
- De datums rekende ik vooraf met een script uit; de testdocstring noemt de uitkomsten.

## Wat kon beter
- De grenzen (dag 56, 6 maanden, begin voor vandaag) stonden niet in de ADR; ik moest kiezen. Dat staat nu in de docstring van `app/domein/dashboard.py`.
- Een activiteit van meerdere dagen toont ook de waarschuwingen van dagen buiten de periode. Dat volgt uit de bestaande regel van de kalender; ik heb het zo gelaten.

Na de review bleek dat mijn mutatiecheck alleen de grenswaarden dekte. Mutanten in de sjabloonweergave (getoond getal, lesnummer, statuslabel, `t/m`) en op een ongebruikte kolom (`einddatum` in plaats van `datum`) overleefden, omdat mijn testdata alleen eendaagse activiteiten had en geen test een getoond getal las. Voortaan zet ik per getoond element en per kolom in de query een mutant neer voordat ik de tests oplever.

## Wat deed je zelf goed
- Mutatiecheck: grenswaarden tijdelijk op 57 dagen en 7 maanden gezet; drie tests faalden, daarna teruggezet.
- Contrast per token getoetst in licht en donker met een script.

## Wat heb je onderweg verbeterd
- `ideeen.venster` gebruikt nu `plus_maanden`, zodat er één maandenrekening is.
- Een zwakke assertie (`or True`) en een omweg met `replace` in mijn eigen tests vervangen.

## Wat kan structureel beter in de opdracht
- Zet in de opdracht: "ADR-tekst met een periode zonder grens (tot en met, vanaf, overlap) krijgt de uitleg in de ADR vóór de bouw, zodat de bouwer niet kiest."
- Zet in de opdracht: "De navigatiebalk (#110) veroorzaakt de overloop op 360 px; noem in de screenshotstap dat de maat van `scrollWidth` daardoor niet 360 is."
