# Terugblik Aegis, security-review M1-07 (worker en opschoning)

**Datum:** 2026-12-23
**Taak:** security-review van de gestagede diff van story M1-07 (issue #9), vóór de commit.

## Wat ging goed

De opdracht noemde de focuspunten en de bronnen bij bestandsnaam. Daardoor kon ik de diff gericht lezen: migratie `0003` naast `0002`, de foutafhandeling in `app/taken.py` en de validatie in `app/config.py`.

## Wat kon beter

De downgrade-test in `tests/test_migraties.py` controleert tabellen en kolommen, maar geen rechten. Daardoor bleef onopgemerkt dat de kolomrechten op `taakrun` na een downgrade blijven staan.

## Wat deed je zelf goed

Ik heb de database niet aangeraakt. De gedeelde testdatabase werd tegelijk door Sentinel gebruikt, en een upgrade en downgrade daarop had zijn run kunnen verstoren. De bevinding volgt uit de werking van PostgreSQL: een kolomrecht verdwijnt alleen met de eigen kolom.

## Wat heb je onderweg zelf verbeterd

Ik heb de check-dan-lock-volgorde in `ronde` als adviespunt gehouden en niet als blokkade. De opschoning is idempotent en er draait één worker.

## Wat kan structureel beter in de opdracht of de afspraken

Zet in de opdracht: een migratie die rechten geeft, heeft een test die na de downgrade met `has_table_privilege` of `has_column_privilege` nagaat dat de rol het recht kwijt is.
