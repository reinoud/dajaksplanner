# Terugblik Sentinel, review #59 meldroute

Datum: 2026-12-28. Taak: review vóór commit van SECURITY.md, `.github/workflows/audit.yml`, CHANGELOG.md en `documentatie/beheer/bijwerken.md` (issue #59). Oordeel: akkoord, met twee kleine tekstpunten.

## Wat ging goed

De opdracht noemde precies wat te toetsen was: criteria 2 en 3, de pin tegen `test.yml` en de vraag of `uv audit` zonder `uv sync` werkt. De diff was klein en de pins kwamen overeen.

## Wat kon beter

De vraag of GitHub een mislukte geplande run meldt, is niet lokaal te bewijzen. Ik heb die beantwoord uit kennis van GitHub (melding aan wie de cron het laatst wijzigde, volgens diens meldinginstellingen), niet met een proefrun.

## Wat deed ik zelf goed

Ik heb `uv audit` gedraaid in een kopie met alleen `pyproject.toml` en `uv.lock` in de scratchpad (geen `.venv`, exit 0), en met een verzonnen project op `requests==2.25.0` bevestigd dat een bekende kwetsbaarheid exit 1 geeft. Zo is criterium 3 echt getoetst en niet alleen gelezen.

## Wat heb ik onderweg verbeterd

Eerst wilde ik alleen controleren of het commando slaagt. Daarna heb ik ook het falende pad getoetst, omdat het criterium juist daarop rust.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: bij een geplande workflow toetst de reviewer ook het falende pad (exitcode bij een bekende kwetsbaarheid) en wie de melding krijgt.
