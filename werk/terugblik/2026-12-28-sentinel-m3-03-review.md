# Terugblik Sentinel, review M3-03 (#91)

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor M3-03 "Vakanties van de rijksoverheid": testdekking, migratie 0015, imagebouw en documentatie.

## Wat ging goed

De opdracht noemde de bronnen, de leidende ADR, de omgeving en wat de regie al had getoetst. Daardoor hoefde ik de proxyproef niet opnieuw te draaien en kon ik direct aan de mutanten beginnen. De tests van de bouwer zijn sterk: 27 van de 28 mutanten werden gedood, en de ene die bleef leven is gelijkwaardig aan de code.

## Wat kon beter

Mijn eerste reeks mutanten op `bronnen` liep leeg ("no tests ran"), omdat zsh een variabele met twee paden niet splitst. Dat kostte een run van een paar minuten. Ook kopieerde ik in eerste instantie een proefbestand naar `tests/` van de worktree. De classifier hield dat tegen, en terecht.

## Wat deed ik zelf goed

Ik bouwde één plugin die de code van een functie vervangt (`__code__`), ook achter een decorator, en een variant die een `GRANT` in de migratie overslaat. Zo bleef de worktree onaangeroerd. Een gecombineerde mutant (elif en WHERE samen weg) liet zien dat de bewering in de docstring van 0015 niet klopt: de kolomrechten beschermen een aangepaste rij niet.

## Wat heb ik onderweg verbeterd

Ik verving een mutant die gelijkwaardig bleek (de lijst met aanroepen leeg maken in de except-tak) door een zinvolle (`site_leeg` niet melden). Ook breidde ik de plugin uit met meerdere vervangingen per mutant.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Geef in scripts testpaden als bash-array of draai ze via een bash-script; zsh splitst een variabele niet op spaties."
Zet in de opdracht: "Toets elke bewering in een docstring of document over een beveiliging ('ook als de code fout gaat') met een mutant die de code-bescherming weghaalt."
