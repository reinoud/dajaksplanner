# Terugblik Sentinel, herreview M3-08

Datum: 2026-12-28. Taak: herreview van het herstel in `waarschuwing.js` (redirect bij verlopen sessie) en de nieuwe id-test (issue #95).

## Wat ging goed
- De hersteldiff was klein en apart aangeleverd; de vragen waren precies genoeg om gericht te muteren.
- Elke mutant faalde op de verwachte regel; de identieke kopie slaagde, dus de vervanging van het script werkte.

## Wat kon beter
- De W2-controle `to_have_count(0)` direct na het antwoord is in principe een race: slaagt hij voordat het script de HTML heeft gezet, dan mist hij een fout id. In 4 van 4 runs ving hij de mutant wel.

## Wat deed je zelf goed
- Het script vervangen met een pytest-plugin in de scratchpad die op elke `browser.new_context()` een `route` zet, zonder iets in de worktree te wijzigen. Een identieke kopie als controle meegedraaid.
- Naast "geen id" ook "fout id" gemuteerd, en die vier keer gedraaid om de race te peilen.

## Wat heb je onderweg verbeterd
- Eerst alleen een mutant zonder id gepland; die faalt al op de URL-controle en zegt dus niets over het W2-deel. De mutant met een fout id toetst dat deel wel.

## Wat kan structureel beter in de opdracht
- Zet in de opdracht: "Een `to_have_count(0)` na een antwoord van `fetch` heeft een positief ankerpunt nodig (een tekst die het script zet, of een wachtpunt), anders slaagt hij voordat het script klaar is."
- Zet in de opdracht: "Een mutant op een JavaScript-bestand laad je met `mutant_plugin.py` uit de scratchpad van de herreview M3-08 (route op elke browsercontext), met een identieke kopie als controle."
