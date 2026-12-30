# Terugblik foundation: ADR-012 bijwerken voor milestone 4

**Datum:** 2026-12-30
**Taak:** ADR-012 bijwerken volgens de besluiten V1 tot en met V10 van milestone 4, met het contract van de aanroepen

## Wat ging goed

De opdracht noemde de bronnen, welke leidend is, het woordbudget en de te zoeken oude termen. Daardoor hoefde ik niets te raden. De besluiten in §7 van de backlog waren kort en eenduidig.

## Wat kon beter

Het contract vroeg ontwerpkeuzes die geen V-besluit dekt: hoe het leesverzoek wordt bewaard, of keuzes in `PUT` namen of `wp_id` zijn, en de lengtegrenzen van titel en beschrijving. Ik heb ze vastgelegd op basis van `app/models.py`. Een reviewer moet nagaan of dat binnen de besluiten valt.

## Wat deed ik zelf goed

Ik heb het contract eerst tegen `app/api/openapi.yaml` en `app/models.py` gelegd. Zo kwam de bestaande route `/bronnen/{bron}/lezen-mislukt` boven, en die neemt ADR-012 nu over in plaats van een tweede route. Na de wijzigingen heb ik met grep gezocht naar 5000, vrije tekst, Voorstel en het oude pad.

## Wat heb ik onderweg verbeterd

Het getal 5000 heb ik niet vervangen door een eigen schatting. Het staat als open meetpunt voor M4-02. De toevoeging "les 2 van 4" heb ik naar de API verplaatst, zodat de container één veld minder hoeft te kennen.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: "Noem bij een contract tussen twee lijnen welke bestaande route of tabel hergebruikt mag worden, en of foundation ontwerpkeuzes buiten de V-besluiten zelf mag maken of als F-punt moet voorleggen."
