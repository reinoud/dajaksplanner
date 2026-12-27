# Terugblik Prism, #84 variant E

Datum: 2026-12-27. Taak: kleuren van variant E in het maandraster van de kalender.

## Wat ging goed
Het issue was een volledig contract: elke vorm, kleur en combinatie stond erin. Het domein had al per dag alle klassen, dus er hoefde geen klasse bij en de verborgen tekst bleef gelijk. Het render-script van de vorige review gaf direct screenshots.

## Wat kon beter
Het issue zegt dat het cijfer op elk vlak 4,5:1 haalt en het feestdagcijfer 3:1, maar rood op geel (4,47) en op lichtblauw (4,16) haalt de eerste norm niet. Dat vroeg een keuze die niet in het issue stond. Ook botsen "vandaag onderstreept" en "feestdag op activiteit rode onderstreep" op één dag.

## Wat deed ik zelf goed
Eerst het beeld gebouwd en bekeken, daarna pas de tests. Contrast met een script gemeten in plaats van geschat.

## Wat heb ik onderweg verbeterd
De idee-rand kreeg een witruimte rond het vlak (padding met `background-clip: content-box`), zodat een gestippelde accentrand zichtbaar blijft om een accentvlak. De activiteitsregel heeft twee klassen, zodat hij het geel en de gradient altijd overstemt.

## Wat kan structureel beter
Regel voor de volgende opdracht: "Noem bij elk contrastcriterium welke tekst onder welke norm valt (gewoon 4,5:1, vet of groot 3:1), en zeg wat voorgaat bij botsende opmaak op één dag, zoals twee onderstrepingen."

## Ronde 2 (variant F)
Het besluit kwam als commentaar op het issue, met de gradiënten letterlijk; dat maakte de ronde klein. De hoeken pasten in drie extra selectors met `:is()` op de bestaande klassen, zonder klasse of domeinwijziging. Het feestdagcijfer kreeg een eigen donkerder rood (`--pl-feestdag-cijfer`, #9B2C2C) en haalt nu 6,15 op geel en 5,73 op lichtblauw, dus de open vraag uit ronde 1 is opgelost. Controle: de dag 27 april 2027 (vakantie, tocht en activiteit) toont beide hoeken. Structureel: zet in de opdracht welke contrastnorm bij welk element hoort vóór de bouw, dan hoeft er geen tweede ronde voor.
