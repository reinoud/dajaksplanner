# Terugblik Aegis, herreview van het herstel van #180 en #187

Datum: 2026-12-30. Taak: security-herreview van het herstel van AEG-01 (`codeer` met een losse surrogaat) in `fix/180-grens-lezing`.

## Wat ging goed

De twee diffs maakten het verschil met de vorige review in één `diff` zichtbaar. Het herstel was klein: één argument in `codeer` en één `try` rond de meting. De gerichte tests (317 container, 190 API) slaagden zonder overgeslagen tests.

## Wat kon beter

De API-kant van vraag 2 had geen test in de werkmap voor `/bronnen/vakanties` en `/bronnen/evenementen`; ik moest die zelf in de scratchpad schrijven. Mijn eerste scratchpadtest faalde op een tokennaam van één teken.

## Wat deed je zelf goed

Ik stuurde de body zoals `codeer` hem schrijft naar de echte API, in plaats van het gedrag uit `_periode` af te leiden. Een mutant met de oude `codeer` (via een pytest-plugin in de scratchpad, zonder de werkmap te wijzigen) liet zien dat twee van de drie nieuwe tests de regressie vangen.

## Wat heb je onderweg zelf verbeterd

Ik controleerde ook een randgeval buiten de opdracht: twee losse helften na elkaar worden in de API één geldig teken. Dat gebeurde vóór #180 ook al met `ensure_ascii=True`, dus het is geen regressie.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Meldt de bouwer API-gedrag dat hij heeft gemeten, vraag dan om die meting als test in de werkmap, niet alleen als zin in de terugblik."
- Zet in de opdracht: "Een mutant zonder de werkmap te wijzigen: een plugin in de scratchpad die de functie vervangt, met `PYTHONPATH=<scratchpad> uv run pytest -p <plugin> <tests>`."
