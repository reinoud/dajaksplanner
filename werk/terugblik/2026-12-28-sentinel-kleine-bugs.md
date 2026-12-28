# Terugblik: sentinel, review kleine bugs (#58, #38, #61, #62)

Datum: 2026-12-28. Taak: review van de gestagede diff in `dajaks_planner-bugs` op testdekking, met mutanten.

## Wat ging goed
- De briefing noemde de omgeving, de database en de fixtures; de basisrun slaagde in één keer (129 geslaagd, 0 overgeslagen).
- Alle negen mutanten werden gedood, elk door de test die erbij hoort.

## Wat kon beter
- De bouwer gaf zijn mutanten niet als letterlijke tekst door; ik heb ze uit de issues afgeleid. Of ze gelijk zijn aan die van de bouwer, weet ik niet.
- `from app import gebruikers` geeft de blueprint, niet de module; de eerste mutantrun faalde daarop.

## Wat deed je zelf goed
- Een plugin (`-p mut`) die per mutant alleen de functie (`__code__`) of het sjabloon (via een loader in de scratchpad) vervangt; de worktree bleef ongewijzigd.
- De foutpagina's 400, 403 en 404 voor een ingelogde gebruiker apart nagelopen; zo kwam de 400 na een CSRF-fout boven.

## Wat heb je onderweg verbeterd
- De import in de plugin via `importlib.import_module("app.gebruikers")`.
- De reproductie voor 400 eerst op een route zonder POST (405); daarna op een POST-route.

## Wat kan structureel beter in de opdracht
- Zet in de opdracht: "De bouwer geeft elke gevangen mutant als letterlijke vervanging (oud en nieuw) in zijn oplevering, zodat de reviewer dezelfde mutant draait."
- Zet in de opdracht: "Een besluit van de stakeholder dat iets op het scherm vraagt, staat als acceptatiecriterium in het issue, niet alleen als besluitregel."
