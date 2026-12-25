# Terugblik Sentinel, review #72 (relatief vanaf de tijdwissel)

Datum: 2026-12-25. Taak: review van de gestagede diff voor #72 op `feature/72-relatief-tijdwissel`.

## Wat ging goed
De diff was klein en de opdracht noemde de vragen precies. De suite (1547 geslaagd, 0 overgeslagen) en één alembic-head waren snel bevestigd. Tien van de elf mutanten werden gevangen.

## Wat kon beter
De opdracht vroeg naar de downgrade met een FK-keten; die vraag leverde de enige bevinding op. De bouwer had die keten zelf in de migratietest kunnen zetten.

## Wat deed ik zelf goed
De mutaties draaiden op een kopie van de werkmap in de scratchpad, met de venv van de worktree, zodat de werkmap ongewijzigd bleef. De downgrade heb ik met een reproductie aangetoond en niet alleen beredeneerd.

## Wat heb ik onderweg verbeterd
Een mutant matchte twee plekken in `tochten.py`; het script weigert dat met een assert, en ik heb de zoektekst preciezer gemaakt.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: "Een downgrade die rijen verwijdert, krijgt een test met een rij die via een FK met RESTRICT naar zo'n rij verwijst."
