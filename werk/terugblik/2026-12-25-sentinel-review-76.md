# Terugblik Sentinel, review #76 en #67

Datum: 2026-12-25. Taak: review van de gestagede diff voor de SBOM bij elke release (#76) en `--ignorefile .trivyignore` (#67).

## Wat ging goed
De opdracht noemde de vragen, het lokale image en het Trivy-image. Daardoor kon ik de stap SBOM en de stap Trivy echt nabootsen in plaats van ze alleen te lezen.

## Wat kon beter
Het effect van `--ignorefile` is lokaal alleen indirect te tonen (debugregel "Found an ignore file"), omdat het lokale image geen kwetsbaarheid heeft die met een waiver te onderdrukken is.

## Wat deed ik zelf goed
Naast de positieve proef een negatieve: een ontbrekend ignorebestand geeft een fout, dus een typfout in het pad valt op.

## Wat heb ik onderweg verbeterd
De SHA's niet alleen opgezocht als commit, maar ook vergeleken met de tags v7.0.2 en v8.0.2.

## Wat kan structureel beter in de opdracht
Zet in de opdracht: noem bij een CI-review welk lokaal image een bekende kwetsbaarheid heeft, zodat de reviewer een waiver echt kan laten werken.
