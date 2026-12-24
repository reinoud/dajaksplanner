# Terugblik: herreview tests M2-08 (#35)

Datum: 2026-12-24
Taak: herreview van vier nieuwe tests in `tests/test_activiteiten.py` (worktree `dajaks_planner-m208`), met twee mutanten.

## Wat ging goed

Beide mutanten waren in een paar minuten te draaien. De werkmap stond na afloop gelijk aan de staging (`git diff --stat` leeg) en de 49 tests van het bestand slaagden opnieuw.

## Wat kon beter

De opdracht noemde voor de kalender "regel 432" en de tekst `van - timedelta(days=28)`. In de code staat de marge op regel 121 als `timedelta(days=7 * AANTAL_LESSEN)`. Ik moest de bedoelde regel zelf zoeken.

## Wat deed je zelf goed

Ik keek niet alleen of de test faalde, maar ook waar. De mutant `if True:` doodt de test al bij het opslaan (500 door de unieke sleutel), niet bij de controle na `vul_aan`. Met een variant in de scratchpad (verplaatsen naar 2029, waar geen idee staat) heb ik laten zien dat de controle na `vul_aan` zelf ook werkt: daar voegt de taak onder de mutant een tweede idee toe.

## Wat heb je onderweg zelf verbeterd

`sed -i ''` faalde in deze shell (GNU sed in het pad). Ik ben overgestapt op python3 voor tekstwijzigingen. Een scratchtest buiten `tests/` vond de module `tests` pas met `PYTHONPATH` naar de worktree.

## Wat kan structureel beter

Zet in de opdracht: "Geef bij een mutant de regel als letterlijke tekst uit de gestagede code, niet als regelnummer uit de diff."
Zet in de opdracht: "Meld bij een mutant ook op welke regel van de test die faalt; een test die op een andere stap faalt dan haar naam zegt, is een advies."
