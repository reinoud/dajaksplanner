# Terugblik: herreview 2 Dependabot Traefik en Trivy

**Datum:** 2026-12-28
**Taak:** tweede herreview van de gestagede wijziging op `chore/dependabot-traefik-trivy` (Traefik v3.8.1, Trivy 0.77.0), alleen ADR-013 en documentatie.
**Oordeel:** akkoord, met drie adviezen.

## Wat ging goed
De opdracht noemde de drie open punten, de diffs en wat al getoetst was. Daardoor kon de review zich beperken tot de documentatie en was hij in een paar aanroepen klaar. De zoektermen voor vraag 2 waren concreet en leverden een volledige lijst op.

## Wat kon beter
Vraag 2 maakte geen onderscheid tussen historische tekst (de sectie 0.2.0 in `CHANGELOG.md`, de stand in `docs/PROJECT-OVERLAY.md`) en tekst die nu geldt. Die treffers moest ik zelf wegen. Ook stond niet in de opdracht of een ADR naar `documentatie/` mag linken, dus of het ontbreken van een link in ADR-013 regel 47 telt.

## Wat deed ik zelf goed
Ik heb de handeling in `bijwerken.md` gelezen als een beheerder die hem moet uitvoeren, en zo gezien dat de bron van de digest van de gedeelde Traefik niet genoemd wordt. Dat heb ik als advies gemeld, omdat de handeling zonder digest ook werkt.

## Wat heb ik onderweg zelf verbeterd
Ik zocht eerst alleen op de drie opgegeven termen. Daarna heb ik ook op `3.8.1` en op de verwijzingen in `draai.sh` en `dependabot.yml` gezocht, omdat die commentaren naar `installatie.md` wijzen en niet naar het blok Proxyproeven.

## Wat kan structureel beter
Zet in de opdracht: "Treffers in een afgesloten release in `CHANGELOG.md` en in de stand van `PROJECT-OVERLAY.md` zijn historisch en tellen niet als tegenspraak; meld ze alleen als ze de huidige regel verkeerd weergeven."
