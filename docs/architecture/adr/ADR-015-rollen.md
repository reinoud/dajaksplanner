# ADR-015 Rollen en autorisatie

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.3.0
**Bron:** afgeleid van botenloodsbeheer ADR-015 v1.3.2; besluiten van de stakeholder van 2026-12-23

## Context

De stakeholder besloot tot drie rollen: beheerder, bewerker en kijker. Een bewerker plant en wijzigt activiteiten van alle commissies en past vaste activiteiten, evenementen en vakanties aan. Er is geen commissie per account.

## Besluit

**Rolmodel.** Elk account heeft één rol in `gebruiker.rol`, met de check `rol IN ('beheerder', 'bewerker', 'kijker')` en zonder standaardwaarde. De rol wordt bij elk verzoek uit de database gelezen en staat nooit in de sessiecookie. Een rolwijziging geldt bij het volgende verzoek.

| Handeling | Kijker | Bewerker | Beheerder |
|-----------|--------|----------|-----------|
| Kalender, lijst met mogelijkheden en dashboard bekijken | ja | ja | ja |
| Eigen inlogmethodes beheren in Profiel | ja | ja | ja |
| Activiteiten plannen, wijzigen, "andere datum", "dit jaar niet", "toch plannen" | nee | ja | ja |
| Vaste activiteiten, evenementen, vakanties en feestdagen aanpassen | nee | ja | ja |
| Planningslog bekijken | nee | ja | ja |
| Wekelijkse tochten instellen (ADR-016) | nee | nee | ja |
| Concept naar WordPress, leesverzoek, opdracht opnieuw openen, concept terugzetten op klaar | nee | nee | ja |
| Accounts, tokens, technisch log en status | nee | nee | ja |

**Standaard geweigerd.** Na het laden van het account volgt één controle. Is de rol beheerder, dan mag alles. Anders moet het endpoint in de vaste lijst van de rol staan: `KIJKER_TOEGESTAAN` of `BEWERKER_TOEGESTAAN`, waarbij de tweede de eerste bevat. Anders volgt 403. Een onbekende rol wordt geweigerd. Een nieuwe route is dus dicht voor kijker en bewerker tot hij bewust in een lijst staat.

Een test loopt `app.url_map` langs en doet voor elke route buiten de lijst elke methode als kijker en als bewerker: 403. Een tweede test eist dat elk endpoint in de lijsten bestaat. De blueprints `health` en `api` hebben geen sessie en vallen erbuiten.

**Laatste beheerder.** Rol wijzigen, blokkeren en verwijderen vergrendelen eerst alle actieve accounts (`FOR UPDATE`). Onder dat slot blijft minstens één actieve beheerder over die kan inloggen. Een racetest laat twee beheerders tegelijk elkaar bewerker maken.

**Uitnodigen en rol wijzigen.** Het uitnodigingsformulier vraagt de rol zonder voorkeuze. `POST /gebruikers/<id>/rol` vraagt een recente inlog (ADR-001). Het log krijgt `gebruiker.uitgenodigd` met `rol` en `gebruiker.rol_gewijzigd` met `rol: [oud, nieuw]`, in het technische log. Opnieuw uitnodigen houdt de rol van het account; een uitnodiging met een andere rol wordt geweigerd. Een rol wijzigt alleen via `POST /gebruikers/<id>/rol` (besluit stakeholder 2026-12-24, #22).

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Commissie per account | Besluit van de stakeholder: een bewerker werkt voor alle commissies |
| Goedkeuring door een beheerder van wijzigingen aan vaste gegevens | Besluit van de stakeholder: de wijziging geldt direct, de beheerder ziet haar in het log |
| Decorator per route | Wie hem vergeet, opent de route |
| Tabel met rechten per rol | Drie vaste rollen passen in één kolom en twee lijsten |

## Gevolgen

- Een bewerker kan vaste gegevens fout zetten; de beheerder ziet het in het filter **Vaste gegevens door bewerkers** (ADR-006) en herstelt met de hand.
- Restrisico: een verzoek dat loopt tijdens een rolwijziging eindigt nog met de oude rol.
- De rol bewerker vervangt de "invuller" uit het ontwerp.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Wekelijkse tochten en concept terugzetten alleen voor de beheerder |
| v1.2.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.3.0 | 2026-12-24 | Opnieuw uitnodigen houdt de rol; een rol wijzigt alleen via de rolroute (#22) |
