# Terugblik Bedrock, herstel na review #206 en #207

**Datum:** 2026-12-31
**Taak:** de grens van 3 `POST`'s per opdracht herstellen na de reviews van aegis en sentinel

## Wat ging goed

De tabel met gebeurtenissen en tellerstanden was exact genoeg om de code in één keer goed te zetten: tellen vlak vóór de aanroep, wissen na een 200-melding. Elke rij werd één test, en de drie mutanten faalden op de bedoelde tests.

## Wat kon beter

De eerste mutant voor "geen `pop` na 200" paste niet, omdat `ruff format` de regel had afgebroken; ik zag dat pas aan een `AssertionError` van mijn eigen script. Een bestaande test ("de teller van de ene opdracht raakt de andere niet") ging stuk door het nieuwe wissen en moest van doel veranderen.

## Wat deed ik zelf goed

Ik liet de nieuwe regel eerst een bestaande test breken (de vierde `POST` na een geslaagde `onzeker`-melding) en zag daaraan dat die test de mislukte melding moest nabootsen met `resultaat_status=500`, in plaats van de regel te verzwakken. De mutanten draaide ik op een bewaarde kopie van de bestanden en zette ze terug na elke run.

## Wat heb ik onderweg zelf verbeterd

De pre-teller en de `onzeker` bij de derde `POST` zelf gaven eerst twee plekken met dezelfde grens. Ik heb één hulpfunctie `_nog_open` gelaten die alleen de teller leest. In de test voor de codering van `[` controleer ik nu met de echte leesfuncties van `wordpress.py`, niet met `html.unescape`.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: bij een teller of grens staat in een tabel per gebeurtenis wat er telt, wanneer de teller weg gaat en wat de nep-planner daarbij doet (200 of een fout), want daar zat het gat dat de review vond.
