# Terugblik apex: voorstel milestone 4

**Datum:** 2026-12-29
**Taak:** backlogvoorstel milestone 4 (koppeling met WordPress), `werk/backlog/milestone-4-wordpress.md`

## Wat ging goed

De opdracht noemde de bronnen bij naam en zei welke leidend is. Daardoor kon ik direct werken. Met de backlog van M3 als sjabloon lagen opbouw en toon vast. De tabel "Aanroepen naar de planner" in ADR-012 is een bruikbaar contract om twee lijnen naast elkaar te laten bouwen.

## Wat kon beter

Ik schreef het hele document in één keer en telde pas daarna, tegen de opdracht in (tellen na de eerste twee onderdelen). M4-02 kwam uit op 202 woorden en moest in drie rondes worden ingekort.

## Wat deed je zelf goed

Ik keek in de code naast de ADR's. Zo vond ik dat `niveau` in `app/models.py` vrije tekst is, terwijl ADR-012 een getal 0 tot 3 verwacht (V2). Ook vond ik dat een activiteit die alleen op de site staat geen commissie en soort heeft (V5), en dat de grens van 2 MB niet past bij 5000 activiteiten (V10).

## Wat heb je onderweg zelf verbeterd

De regel "Hangt af van" stond dubbel, in de story en in §4. Ik heb hem uit de stories gehaald. Ook heb ik de woordtelling per story met een script gecontroleerd in plaats van op het oog.

## Wat kan structureel beter

Zet in de opdracht: "Vergelijk elk veld uit het API-contract van de ADR met het model in `app/models.py` en meld elk verschil in type of lengte als open vraag."

Zet in de opdracht: "Tel per onderdeel met `awk` op koppen; de kopregel telt mee in de grens per story."
