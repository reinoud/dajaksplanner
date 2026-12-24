# ADR-001 Inloggen

**Status:** Vastgesteld, 2026-12-23
**Datum:** 2026-12-23
**Versie:** v1.4.0
**Bron:** afgeleid van botenloodsbeheer ADR-001 v1.4.0; besluiten van de stakeholder van 2026-12-23

## Context

De planner heeft enkele tientallen accounts: beheerders, bewerkers en kijkers (ADR-015). De accounts staan los van botenloodsbeheer. Wie inlogt, ziet de planning van de vereniging en kan als bewerker of beheerder activiteiten wijzigen en concepten naar de website laten zetten. Gebruikers zijn vrijwilligers zonder IT-achtergrond; de oplossing blijft daarom klein.

## Besluit

**Methodes.** Een gebruiker logt in met een passkey (WebAuthn, user verification verplicht) of met een wachtwoord plus TOTP. Hij kiest bij de uitnodiging een of beide, en voegt later in Profiel een methode toe of trekt er een in. Elk account houdt minstens één volledig ingestelde methode. Een wachtwoord zonder TOTP bestaat niet.

**Uitnodiging.** Een beheerder maakt een account aan met een rol en krijgt één link te zien: 32 willekeurige bytes, 24 uur geldig, één keer te gebruiken. De database bewaart alleen de hash. Het eerste account komt uit `flask gebruiker uitnodigen <naam>` en is beheerder. Er is geen standaardwachtwoord. Een nieuwe uitnodiging of herstellink voor hetzelfde account vervangt de vorige; de oude link werkt dan niet meer.

| Onderdeel | Keuze |
|-----------|-------|
| Wachtwoord | argon2id (`argon2-cffi`, standaardparameters, herhashen bij zwakke parameters); 12 tot 128 tekens, geen samenstellingsregels, niet gelijk aan de gebruikersnaam |
| TOTP | RFC 6238 (`pyotp`), zes cijfers, 30 seconden, één stap marge; laatst gebruikte tijdstap wordt geweigerd; geheim versleuteld met Fernet en `TOTP_SLEUTEL` (ADR-009); QR-code met segno |
| Herstelcodes | Geen; herstel loopt via een andere beheerder |
| WebAuthn-challenge | In de ondertekende sessiecookie, 5 minuten en één keer geldig; elk gebruik staat in `gebruikte_challenge` |
| Sessie | Ondertekende cookie met account-id en sessieversie, `Secure`, `HttpOnly`, `SameSite=Lax`, 12 uur |

**Brute force.** Traefik beperkt POST op de inlogroutes per IP-adres (ADR-013). De applicatie telt per account mislukte wachtwoord- en TOTP-pogingen; na vijf weigert ze 15 minuten elke wachtwoordinlog voor dat account. Een passkey blijft werken. Een fout geeft altijd dezelfde melding, en bij een onbekende naam rekent de applicatie toch een hash door.

**Herstel.** Een beheerder maakt voor een ander account een herstellink. Dat trekt direct passkeys, wachtwoord, TOTP-geheim en sessies van dat account in. Zijn eigen account herstelt hij zo niet. Zijn alle beheerders hun toegang kwijt, dan gebruikt iemand met servertoegang de CLI.

**Recente inlog.** Een methode toevoegen of intrekken, uitnodigen, herstellen, blokkeren, verwijderen en een rol wijzigen kan alleen binnen 10 minuten na de inlog. Anders volgt eerst een nieuwe inlog. Intrekken, blokkeren en herstel hogen de sessieversie op, zodat de sessies van dat account eindigen. Bij intrekken in Profiel blijft de eigen sessie geldig; de andere eindigen.

**Uitloggen en verwijderen.** Uitloggen wist alleen de cookie van deze sessie. Wie een gestolen sessie vermoedt, laat een beheerder het account herstellen. Een beheerder verwijdert een account echt; de naam blijft in het log, als `actor_naam` van wat het account deed en in de logregel `gebruiker.verwijderd` (ADR-006). Een geblokkeerd account kan een beheerder weer deblokkeren (`gebruiker.gedeblokkeerd`). Uitnodigen en herstellen kunnen pas na het deblokkeren.

## Alternatieven

| Optie | Waarom niet |
|-------|-------------|
| Alleen passkeys | Niet elke gebruiker kan of wil een passkey; de stakeholder koos beide |
| Accounts delen met botenloodsbeheer | Besluit van de stakeholder: eigen accounts; een koppeling maakt beide systemen van elkaar afhankelijk |
| Herstel per e-mail | Vraagt een mailserver; v1 heeft geen mail |
| SMS als tweede factor | Externe dienst met kosten |

## Gevolgen

- Restrisico: wachtwoord met TOTP is te phishen, een passkey niet. De planner raadt de passkey aan en dwingt hem niet af.
- Passkeys hangen aan `planner.dajaks.nl` (`WEBAUTHN_RP_ID`). Een andere domeinnaam vraagt nieuwe passkeys.
- Er blijft altijd een actieve beheerder: een beheerder blokkeert, verwijdert of herstelt zijn eigen account niet (ADR-015).
- E2E-tests gebruiken de virtuele authenticator van Chromium en `pyotp` met een testgeheim, zonder inlogomweg.
- Een mens beoordeelt inloggen, tokens en rechten vóór de planner live gaat.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v1.0.0 | 2026-12-23 | Eerste versie |
| v1.1.0 | 2026-12-23 | Vastgesteld door de stakeholder |
| v1.2.0 | 2026-12-23 | Tweede uitnodiging, uitloggen en verwijderen aangevuld (milestone 1, open vragen 4, 6 en 7) |
| v1.3.0 | 2026-12-23 | Deblokkeren en de naam in de logregel bij verwijderen (M1-05) |
| v1.4.0 | 2026-12-24 | Bij intrekken in Profiel blijft de eigen sessie geldig, zoals criterium 7 van M1-06 |
