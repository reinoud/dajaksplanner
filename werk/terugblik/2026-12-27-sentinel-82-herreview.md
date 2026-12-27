# Terugblik: herreview van #82, kalender als maandraster

**Datum:** 2026-12-27
**Agent:** Sentinel
**Taak:** herreview vóór commit van de staged diff van #82, na herstel van vier punten uit de eerste review

## Wat ging goed

De opdracht noemde de vier punten, de drempels voor contrast en de plek van de tokens en de screenshots. Daardoor kon ik elk punt direct toetsen. Het herstel is klein en volgt het advies uit de eerste review: elke soort een eigen vorm, zodat vakantie, feestdag en activiteit samen zichtbaar blijven op één dag.

## Wat kon beter

De gerichte testrun (e2e kalender en `test_activiteiten.py`) duurde langer dan de time-out van vijf minuten en liep daarna op de achtergrond verder. Ik heb daarom op de suiterun van de regie geleund en dat in mijn oordeel vermeld.

## Wat deed je zelf goed

Ik heb het contrast met een script tegen `app/static/ds/tokens/dajaks.css` gemeten en niet geschat. Daarnaast keek ik op de screenshots naar dagen met meer markeringen, en zag zo dat strepen van buurcellen tegen elkaar aan liggen.

## Wat heb je onderweg verbeterd

Ik heb nagegaan of het donkere thema de tokens verandert. `data-theme` komt in geen template voor, dus alleen de lichte waarden tellen; zo bleef de meting beperkt tot wat de gebruiker ziet.

## Wat kan structureel beter

Zet in de opdracht: "Een e2e-test of gerichte testrun in een review draait met een time-out van tien minuten op de achtergrond; meld het als de run niet klaar is voor je oordeel."

Zet in de opdracht aan de bouwer: "Markeringen op de rand van een cel hebben ruimte tussen de cellen (bijvoorbeeld `border-spacing`), zodat een streep niet bij de buurdag lijkt te horen."
