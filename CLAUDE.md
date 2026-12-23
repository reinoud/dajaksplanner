# Dajaks jaarplanner

Webapplicatie waarmee de commissies van kanovereniging Dajaks hun activiteiten plannen, op `planner.dajaks.nl`, en concepten klaarzetten in WordPress.

- Projectregels staan in `docs/PROJECT-OVERLAY.md`. Lees die eerst.
- Architectuurbesluiten staan in `docs/architecture/adr/`, met een overzicht in de `README.md` daar. Ze zijn afgeleid van botenloodsbeheer (`/Users/reinoud/git/botenloods`, alleen lezen); bij verschil gaat de ADR van de planner voor.
- Governance komt uit `/Users/reinoud/Projects/AI/Prompt Pack/`. Verwijs ernaar, kopieer niets.
- Open werk staat in GitHub-issues van `reinoud/dajaksplanner`.
- Elke feature in een eigen branch, naar `main` via een pull request dat de sessie na review zelf mergt (overlay §4).
- De repository is openbaar: geen echte namen, planning, wachtwoorden, tokens of WordPress-gegevens, ook niet als testdata. `OVERDRACHT.md` en `referentie/` bevatten die wel en blijven buiten git (`.gitignore`).
- Niets op dajaks.nl of op de server zonder akkoord van de stakeholder.
- Houd `README.md` (overzicht van de functies), `CHANGELOG.md` (per release, gelijk aan de releasenotes) en `documentatie/` (gebruikers- en beheerhandleiding) bij met elke wijziging (overlay §4).
- Teksten volgen de skill `schrijfstijl`. Code schrijven en reviewen gebeurt met de skill `ponytail`.
- Agents schrijven hun terugblik in `werk/terugblik/`.
