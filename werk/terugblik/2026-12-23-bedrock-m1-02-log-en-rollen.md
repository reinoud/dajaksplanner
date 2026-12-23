# Terugblik: M1-02 log en databaserollen

Datum: 2026-12-23 (opdracht met datum 2026-12-23). Taak: issue #4, branch `feature/4-log-en-rollen`. Agent: bedrock.

## Wat ging goed

- Besluiten van de regie in het issue waren bindend en concreet; geen vraag nodig.
- Het voorbeeld uit botenloodsbeheer (init-script, bind-mount in lange syntaxis) ging bijna ongewijzigd over.
- De route is echt gedraaid op de dev-stack: `planner_web` krijgt `permission denied` op DELETE, `/health/ready` blijft 200.

## Wat kon beter

- `/health/ready` leest `alembic_version`; `planner_web` had daar geen recht op. Dat stond niet in de opdracht, ik zag het door de stack te herbouwen. Gelukkig vooraf bedacht, maar de opdracht had het kunnen noemen.
- ADR-007 geeft `planner_taken` geen UPDATE op `taakrun`, terwijl een run die start en eindigt dat nodig heeft. Ik volg de ADR en meld het voor M1-07.

## Wat deed je zelf goed

- Rechtentests gebruiken `SET ROLE` en controleren de volledige melding (`permission denied for table logregel`), zodat een weigering om een andere reden (bijvoorbeeld schema) niet als geslaagd telt.
- Test dat modellen en migratie overeenkomen (`compare_metadata`), zodat een afwijking in tijdzone of kolommen opvalt.
- Identiteitskolommen: geen aparte rechten op een reeks nodig, en dat is getest voor beide rollen.

## Wat heb je onderweg verbeterd

- `GRANT USAGE ON SCHEMA public` in de migratie, zodat de rollen ook werken als het schema geen standaardrechten heeft (de testdatabase maakt het schema opnieuw aan).
- Testfout in mijn eigen verboden-veldtest: de waarde "geheim" kwam ook in de veldnaam `totp_geheim` voor.

## Wat kan structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "Noem bij een nieuwe databaserol ook de bestaande queries van de dienst (zoals `/health/ready` op `alembic_version`) die rechten nodig hebben."
- Zet in de opdracht: "Beslis vooraf of `planner_taken` UPDATE op `taakrun` krijgt (hartslag, runstatus); ADR-007 noemt het niet."
- Zet in de opdracht: "De tests mogen rollen aanmaken en vereisen een superuser in `TEST_DATABASE_URL`."
