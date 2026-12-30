# Terugblik Sentinel, review M4-05 (#163), 2026-12-30

Taak: de gestagede wijziging voor de eenmalige import reviewen, mutanten draaien en de volledige suite draaien.

## Wat ging goed

- De opdracht noemde de toetsbasis per bestand, de keuzes van de bouwer en welke mutanten ik minstens moest draaien. Ik hoefde niets te raden.
- De kopie zonder `.venv` en `.git` werkte met de Python van de worktree, zonder eigen `uv sync`. De worktree bleef ongemoeid.
- 17 van de 20 mutanten sneuvelden. Elk criterium van #163 heeft een test die faalt op een mutant.

## Wat kon beter

- Mijn eerste mutant voor de rollback in de CLI zocht een regel die drie keer in `app/cli.py` staat. De controle in het script ving dat af, maar de run stopte daar en ik moest de laatste drie mutanten apart draaien.
- De volledige suite met E2E duurt lang. Ik had hem nog eerder moeten starten, vóór het lezen van de diff.

## Wat deed je zelf goed

- Ik controleerde de opmerking in de code ("ook een te diep geneste lijst") met een echte aanroep. `json.loads` geeft dan `RecursionError`, die `except ValueError` niet vangt. De test "te diep" slaagt alleen omdat hij naar de exitcode kijkt.
- Ik controleerde de handleiding tegen `/status` en vond dat die pagina de lezing van WordPress nog niet toont.

## Wat heb je onderweg zelf verbeterd

- De mutant "slot na de controles" vangt `Bezet` nu net als het origineel af, zodat hij alleen de volgorde test en niet sneuvelt op een andere melding.
- Na de mutantenrun controleerde ik met `diff -r` dat de kopie weer gelijk is aan de worktree.

## Wat kan structureel beter in de opdracht

- Zet in de opdracht: "Een test voor een foutpad controleert de melding, niet alleen de exitcode; een onverwachte exceptie geeft ook een exitcode die niet 0 is."
- Zet in de opdracht: "Controleer elke verwijzing in een handleiding naar een scherm (zoals `/status`) tegen de template."
- Zet in de opdracht: "Een mutant vervangt tekst die precies één keer voorkomt; neem genoeg regels context mee."
