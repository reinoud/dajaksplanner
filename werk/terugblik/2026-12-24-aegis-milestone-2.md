# Terugblik aegis: statische securityanalyse milestone 2

**Datum:** 2026-12-24
**Taak:** statische securityanalyse na milestone 2 (commit 52e3b5d), rapport `werk/review/2026-12-24-aegis-milestone-2.md`

## Wat ging goed

De opdracht noemde de fixtures, de klokregel, het draaicommando en de bestaande issues. Daardoor stonden de reproducties binnen een paar rondes. De lijst open issues voorkwam een dubbele melding: de race rond `herreken` werd een reactie op #47 in plaats van een nieuw issue.

## Wat kon beter

De opdracht vroeg "test boven 2^63", maar de kolommen zijn `integer`. De echte grens ligt bij 2^31, en daar zat de bevinding. Ik heb eerst met 2^64 getest en pas daarna de grens zelf. Een `sed -i ''` met `cd` ervoor mislukte op macOS; met python3 ging het meteen goed.

## Wat deed ik zelf goed

Elke weigering heeft een positieve controle en een controle op het uitblijven van het effect (status, naam, aantal rijen, logregels). De race heb ik deterministisch nagespeeld met een tweede app-context tussen laden en flush, met een controle zonder die tweede bewerker. Voor de eigenaar van de tabellen in de dev-database heb ik alleen gelezen, in een read-only transactie.

## Wat heb ik onderweg verbeterd

De reproductie van AEG-M2-01 heb ik geparametriseerd over 2^31 − 1, 2^31 en 2^64, zodat de grens zelf in het bewijs staat. De tegenspraak tussen ADR-007 en migratie 0009 heb ik als reactie bij #48 gezet in plaats van als losse bevinding.

## Wat kan structureel beter

Zet in de opdracht: "Toets grote getallen op de grens van het kolomtype (`integer`: 2^31, `bigint`: 2^63), en zoek met grep naar elke `db.session.get` met een id uit verzoek of sessie, ook in blueprints buiten de nieuwe stories."
