# Terugblik Sentinel, herreview herstel M1-06

**Datum:** 2026-12-24
**Taak:** herreview van de hersteldiff voor M1-06 (passkeynaam, `WEBAUTHN_RP_ID`, fouttest bij intrekken, README, ADR-001 v1.4.0)

## Wat ging goed

De opdracht noemde per punt het gewenste gedrag, het bestand en de test. Daardoor kon ik elk punt direct tegen de diff leggen. De hersteldiff stond als los bestand klaar, zodat ik de al goedgekeurde 38 bestanden niet opnieuw hoefde te lezen. Het suitescript werkte zonder aanpassing: 344 geslaagd, 0 mislukt, 0 overgeslagen, ruff schoon.

## Wat kon beter

Het opruimen van mijn kopie in de scratchpad werd tegengehouden, omdat de kopie een eigen `.venv` van ongeveer 258 MB kreeg. De kopie staat er nog. Een kopie zonder eigen virtuele omgeving had dat voorkomen, bijvoorbeeld door `UV_PROJECT_ENVIRONMENT` naar de `.venv` van de worktree te laten wijzen.

## Wat deed ik zelf goed

Ik heb met twee mutaties in een kopie laten zien dat de nieuwe tests bijten: de oude naamgeving (`len + 1`) laat de naamtest falen en de oude domeincheck laat de configtest falen. Ik heb ook nagekeken dat de telling via een set van namen geen gat in de grens van 20 geeft: `eigen_account` zet het account onder `FOR UPDATE`, dus twee registraties tegelijk krijgen niet dezelfde naam.

## Wat heb ik onderweg verbeterd

Een grep met `--include=*.md` liep in zsh vast op de glob. Ik heb de zoekopdracht omgezet naar losse paden en patronen met `-e`.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Maak een mutatiekopie in de scratchpad zonder eigen `.venv` (zet `UV_PROJECT_ENVIRONMENT` op de `.venv` van de worktree) en ruim de kopie direct na gebruik op."
