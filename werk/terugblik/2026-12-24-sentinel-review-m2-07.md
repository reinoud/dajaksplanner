# Terugblik sentinel, review M2-07 (#34)

**Datum:** 2026-12-24
**Taak:** review van de gestagede wijziging voor vaste activiteiten en de taak `ideeen`, met de volledige suite.

## Wat ging goed

De opdracht noemde de toetsingsgrond in volgorde van gezag, de vragen als vraag en de afwijkingen van de bouwer apart. Daardoor kon ik per vraag direct de code, de test en een mutant naast elkaar leggen. De volledige suite (1347 geslaagd, 0 overgeslagen, 12 E2E) draaide in één keer in de voorgrond.

## Wat kon beter

De afwijking "vorm `datum` schuift niet bij overslaan" staat in de terugblik van de bouwer, maar niet in ADR-016. Ik moest zelf vaststellen dat de ADR hierover zwijgt. Een afwijking van de bouwer die een regel van de ADR raakt, hoort vóór de review in de ADR of als open besluit in het issue.

## Wat deed ik zelf goed

Ik heb acht mutanten gedraaid op de beschermende voorwaarden (eigen datum, klaar, verleden, verwijderen, kring, relatief); zeven vallen om, de achtste is gelijkwaardig omdat `ON CONFLICT` hem opvangt. De rechten heb ik met een eigen query vóór en na de downgrade opgevraagd, in plaats van de test van de bouwer over te nemen.

## Wat heb ik onderweg verbeterd

Ik heb de mutanten via een plugin in de scratchpad gezet die alleen de gewijzigde functie vervangt, zoals de briefingchecklist vraagt, en ze alleen op `tests/test_vaste_activiteiten.py` met `-x` gedraaid. Dat hield elke run onder de twintig seconden.

## Wat kan structureel beter

Zet in de opdracht: "Staat een afwijking van de bouwer niet in de ADR, leg dan vóór de review vast of de stakeholder haar overneemt; anders toetst de reviewer tegen de ADR-tekst."
