# Terugblik Sentinel, herreview M2-05 (#32)

**Datum:** 2026-12-24
**Taak:** herreview van de planregels na herstel van de importtest, de test op de `ValueError` van `relatief` en de besluiten van 2026-12-24.
**Oordeel:** akkoord.

## Wat ging goed

De losse hersteldiff maakte de herreview kort. De opdracht noemde de verwachte uitkomst per besluit (21 mei, 11 feestdagen), dus de tests waren direct te toetsen. Ruff en de volledige suite slaagden: 1136 geslaagd, 0 mislukt, 0 overgeslagen, met E2E.

## Wat kon beter

Story M2-05 in `werk/backlog/milestone-2-plannen.md` (criterium 1) noemt Nieuwjaarsdag nog niet. Dat is onvolledig, niet tegenstrijdig, maar de backlog liep niet mee met het besluit.

## Wat deed ik zelf goed

Vier mutanten in plugins in de scratchpad, zonder de worktree te raken: een kopie van de planregels met `from ..models import db` in `tochten.py`, de oude `relatief`, `relatief` zonder controle op de weekdag en de oude importhulp. Alle vier vallen om. De combinatie van de kopie met de oude importhulp liet zien dat de oude test de vreemde import miste en dat de parametrize hem nu vangt.

## Wat heb ik onderweg verbeterd

Een extra mutant zonder controle op de weekdag toegevoegd, zodat de nieuwe test op de `ValueError` niet alleen bestaat maar ook iets vangt.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: werk bij een besluit dat een acceptatiecriterium raakt ook de story in de backlog bij, en noem dat bestand in de lijst die de reviewer op oude termen doorzoekt.
