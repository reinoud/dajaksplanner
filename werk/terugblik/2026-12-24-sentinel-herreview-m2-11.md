# Terugblik Sentinel: herreview van de hersteldiff na M2-11 (#11)

**Datum:** 2026-12-24
**Taak:** review vóór commit van de hersteldiff op `fix/11-herstel` (zeven herstelpunten uit de reviews van #11)

## Wat ging goed

De opdracht noemde per herstelpunt het gewenste gedrag, de verwachte test en de mutanten als letterlijke tekst. Daardoor kon ik elke mutant direct op de diff zetten en hoefde ik niets te raden. De suite liep in één keer: 1499 geslaagd, 0 mislukt, 0 overgeslagen. Elke mutant faalde op de verwachte test.

## Wat kon beter

Mijn opruimopdracht voor de kopie in de scratchpad (`rm -rf` op twee mappen) bleef tien minuten hangen in de controle op verwijderingen en liep daarna niet. De kopie staat dus nog in de scratchpad. De opdracht vroeg om `rm` met volledige paden; dat deed ik, maar een map met 267 bestanden valt kennelijk onder een aparte drempel.

## Wat deed je zelf goed

Ik draaide twee extra mutanten: `x_proto=0` en het weglaten van `.split("?", 1)[0]`. Beide faalden op een bestaande test. Ik controleerde ook een echte 500 op `/uitnodiging/<code>` met `PROPAGATE_EXCEPTIONS` uit, in plaats van alleen de directe aanroep van `web.logger.error` uit de test. De shell van "Waivers met einddatum" heb ik met `bash -eo pipefail` getest, zoals GitHub Actions hem draait, op veertien varianten van `.trivyignore`.

## Wat heb je onderweg verbeterd

Ik draaide de mutanten in een kopie zonder `.git` en `.venv`, met de interpreter van de worktree. De worktree zelf bleef ongewijzigd. Die controleerde ik achteraf met `git status`.

## Wat kan structureel beter

Zet in de opdracht: "Kopieer voor mutanten alleen `app/` en `tests/` met de nodige configuratie naar de scratchpad, of laat de kopie staan; een `rm -rf` op een volle kopie wacht op een akkoord dat er in een agentsessie niet komt."
