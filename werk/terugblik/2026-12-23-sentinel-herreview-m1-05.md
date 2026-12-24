# Terugblik: herreview van de hersteldiff M1-05

**Datum:** 2026-12-23
**Taak:** herreview van de hersteldiff voor M1-05 (accounts beheren en herstellen), door Sentinel

## Wat ging goed

De opdracht noemde per herstelpunt het gewenste gedrag. Daardoor kon ik elk punt direct tegen de diff en de code leggen. De hersteldiff stond als los bestand klaar, zodat ik niet de hele gestagede wijziging opnieuw hoefde te lezen. Het suitescript werkte zonder dat ik `.env` hoefde te openen.

## Wat kon beter

De nieuwe test voor de rol op de bevestigingspagina dekt alleen uitnodigen. Rol wijzigen loopt door dezelfde regel code, maar de opdracht vroeg om beide. Ik heb dat als laag punt gemeld en niet als blokkade.

Ik draaide de suite eerst op de achtergrond en stopte zonder oordeel. De regie moest me daarna vragen om af te ronden. De suite duurt ongeveer 40 seconden en hoort in de voorgrond.

## Wat deed ik zelf goed

Ik heb de logcodes in de test vergeleken met de codes in `app/domein/accounts.py` en `app/domein/log.py`. De oude test zocht naar `gebruiker.blokkered` en kon dus nooit falen; de nieuwe test zoekt de echte codes. De beweringen in ADR-001 en de handleiding heb ik tegen de code gecontroleerd, ook dat uitnodigen een geblokkeerd account weigert.

## Wat heb ik onderweg verbeterd

Ik heb geen mutatietest gedraaid. `_weiger` doet een rollback, dus een logregel bij een geweigerde handeling kan niet blijven staan. De logcontrole in de test is daardoor een vangnet en geen hoofdcontrole. Een mutatie had weinig extra gezegd.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: noem bij elk herstelpunt de test die het moet bewijzen, en bij twee varianten (zoals uitnodigen en rol wijzigen) of één test volstaat.
