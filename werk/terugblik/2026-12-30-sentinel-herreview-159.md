# Terugblik Sentinel, herreview M4-01 (#159)

Datum: 2026-12-30. Taak: herreview van de hersteldiff voor SEN-01 tot en met SEN-03.

## Wat ging goed
De opdracht noemde de mutant, de verwachte uitkomst en de toegestane omgeving. Daardoor was de review in een paar stappen klaar: `down -v`, `start.sh`, proeven, tweede `start.sh`, mutanten, ruff.

## Wat kon beter
De hersteldiff stond los, maar of hij ook gestaged was, moest ik zelf nagaan (`git diff` leeg). Dat kan in de opdracht.

## Wat deed je zelf goed
Naast m3b ook de spiegelmutant op de tweede zoekvraag (m3d) gedraaid; die faalt nu ook (ids [19, 20]). Zo is bewezen dat beide zoekvragen het slugfilter toetsen.

## Wat heb je onderweg zelf verbeterd
De mutanten met een vervanging plus `assert` gemaakt en met `diff` getoond, zodat vaststaat dat precies één regel anders was.

## Wat kan structureel beter in de opdracht of de afspraken
Zet in de opdracht: "Een herstel van een proef wordt bewezen met de mutant uit de vorige review én de spiegelmutant; noem beide in de opdracht."
