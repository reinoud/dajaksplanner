# Beoordeling van inloggen, sessies en rechten

**Versie:** v0.1.0 · **Datum:** 2026-12-24 · **Issue:** #31 (M2-10)

Loop deze route zelf na in de browser, vóór de uitrol (#11). Ze toetst inloggen, sessies en rechten per rol. Robottokens (ADR-005) bestaan nog niet en vallen erbuiten. De rem op inloggen, TLS, koppen en de `Secure`-cookie toetst M2-11.

## Voorbereiding

1. Start de dev-stack volgens `lokaal-starten.md`: `http://localhost:8080`.
2. Maak de accounts met `docker compose -f compose.dev.yml exec web flask gebruiker seed`. Je krijgt een link voor Bram (beheerder), Wies (bewerker) en Kees (kijker).
3. Gebruik per persoon een eigen browser of profiel (Bram, Wies, Kees, en een vierde voor Bram); privévensters delen cookies.
4. Houd een authenticator-app klaar. Een passkey werkt met Touch ID of met de virtuele authenticator in Chrome DevTools (tabblad WebAuthn, user verification aan).
5. Handelingen van Bram vragen een inlog van hooguit 10 minuten oud. Log zo nodig opnieuw in (zie G5).

Vink het vakje af of schrijf op wat je zag. Meldingen staan tussen aanhalingstekens.

## A. Account instellen en inloggen

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| A1 | Open Bram's link. Kies **Passkey instellen**. | Ingelogd als Bram, op de startpagina. | [ ] |
| A2 | Open Wies' link. Vul twee verschillende wachtwoorden in, daarna een goed wachtwoord met een foute code. | "De twee wachtwoorden zijn niet gelijk." en "Deze code klopt niet. Probeer de volgende code uit de app." bij het veld. De link blijft werken. | [ ] |
| A3 | Stel Wies in met een goede code, en Kees ook. | Beide ingelogd. | [ ] |
| A4 | Open Wies' link opnieuw. | "Deze link is ongeldig, verlopen of al gebruikt." | [ ] |
| A5 | Log Wies uit. Log in met de code die je net gebruikte. Probeer daarna naam in kleine letters, wachtwoord en de volgende code. | Eerst "Inloggen is mislukt. Controleer je naam, wachtwoord en code. Na vijf fouten is inloggen 15 minuten geblokkeerd." Daarna ingelogd, met één formulier. | [ ] |
| A6 | Log Bram uit. Kies **Inloggen met passkey**, zonder naam. | Ingelogd als Bram. | [ ] |

## B. Foute pogingen en blokkade

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| B1 | Log Kees uit. Log vijf keer in met een fout wachtwoord. Probeer ook een onbekende naam. | Elke keer de melding van A5, ook bij de onbekende naam. | [ ] |
| B2 | Log in als Kees met goed wachtwoord en de volgende code. | Dezelfde melding: 15 minuten vergrendeld. | [ ] |

## C. Herstel vanaf de server

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| C1 | Draai `docker compose -f compose.dev.yml exec web flask gebruiker herstellen Nergens`, daarna met `Kees`. | "Error: Dit account bestaat niet." en voor Kees één link `…/uitnodiging/<code>`. | [ ] |
| C2 | Open de link in Kees' browser en stel opnieuw in (scan de nieuwe QR-code). | Kees is ingelogd. De vergrendeling is weg. | [ ] |

## D. Accounts en rollen (Bram, scherm Accounts)

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| D1 | Nodig Lotte uit als Kijker. | De link staat één keer op het scherm; terug bij Accounts is hij weg. | [ ] |
| D2 | Nodig Lotte opnieuw uit als Kijker. Probeer de oude link. | Nieuwe link; de oude geeft de melding van A4. | [ ] |
| D3 | Nodig Lotte opnieuw uit als Bewerker. | "Dit account heeft al de rol kijker. Nodig opnieuw uit met die rol en wijzig de rol daarna bij Alle accounts." | [ ] |
| D4 | Kies bij Lotte Bewerker en **Rol wijzigen**. | "De rol is gewijzigd." Log: `gebruiker.rol_gewijzigd`, van kijker naar bewerker. | [ ] |
| D5 | Maak Wies kijker; laat haar klikken naar **Vaste activiteiten**. Zet haar terug op bewerker; laat haar opnieuw klikken. | Eerst "Je hebt hier geen rechten voor.", daarna de lijst, zonder opnieuw inloggen. | [ ] |
| D6 | Bekijk Bram's eigen rij. Zet hem op Bewerker. | In zijn rij alleen een rolkeuze. Daarna: "Er moet minstens één actieve beheerder blijven. Maak eerst een andere beheerder." | [ ] |
| D7 | Blokkeer Wies terwijl ze ingelogd is. Laat haar klikken en inloggen; deblokkeer haar en laat haar inloggen. | Haar sessie eindigt, inloggen geeft de melding van A5, na deblokkeren lukt het. | [ ] |
| D8 | Maak een herstellink voor Wies terwijl ze ingelogd is. Laat haar klikken, met het oude wachtwoord inloggen en de link openen. | Haar sessie eindigt, het oude wachtwoord werkt niet en via de link stelt ze opnieuw in. | [ ] |
| D9 | Verwijder Lotte. | "Het account is verwijderd." Haar naam staat in de logregel `gebruiker.verwijderd`. | [ ] |

## E. Vaste gegevens en planning

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| E1 | Wies voegt de vakantie "Testvakantie" (3 t/m 11 juli volgend jaar) en een evenement toe, wijzigt en verwijdert de vakantie. | Een melding per handeling, zoals "De vakantie is toegevoegd." **Feestdagen** heeft geen formulier om toe te voegen. | [ ] |
| E2 | Bram voegt de tocht "Testtocht" toe (zondag, 09:30 tot 12:00, zomertijd). | Opgeslagen. | [ ] |
| E3 | Wies legt de vaste activiteit "Proefles vlakwater" vast (commissie Opleidingen, soort Overig, vorm Maanddag, maand 3, dinsdag, de derde keer, 10:00 tot 12:00). | "De vaste activiteit is toegevoegd." met komende ideeën. | [ ] |
| E4 | Wies voegt via de Kalender een activiteit toe (commissie Opleidingen, soort Overig, een datum de komende maanden). Kees opent die activiteit. | Kees ziet geen knoppen om te wijzigen of te verwijderen en geen log onder de activiteit. | [ ] |
| E5 | Wies en Bram openen **Planningslog** en het filter **Vaste gegevens door bewerkers**. | De regels van E1 tot en met E4 staan erin; het filter alleen Wies' vaste gegevens. | [ ] |

## F. Rechten per rol

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| F1 | Bekijk het menu van elke rol. | Kees: Kalender. Wies: Vakanties, Evenementen, Feestdagen, Kalender, Vaste activiteiten, Planningslog. Bram: ook Tochten, Accounts, Log, Status. | [ ] |
| F2 | Open de paden uit de tabel als Kees, Wies en Bram. | Zoals in de tabel. | [ ] |
| F3 | Uitgelogd: open `/kalender`, `/gebruikers`, `/status.json`, `/health/live` en `/bestaatniet`. | De eerste drie sturen naar `/inloggen`, daarna `ok` en 404. | [ ] |
| F4 | Verstuur in de Console het verzoek hieronder, als Kees naar `/vakanties`, `/activiteiten/toevoegen` en `/gebruikers/uitnodigen`, als Wies naar `/wekelijkse-tochten`. | Overal 403. Er is niets opgeslagen. | [ ] |

```
pad = '/vakanties'
fetch(pad, {method: 'POST', body: new URLSearchParams({csrf_token: document.querySelector('[name=csrf_token]').value, naam: 'Testvakantie', van: '2027-07-03', tot: '2027-07-11', rol: 'kijker'})}).then(r => r.status)
```

| Pad | Kees | Wies | Bram |
|-----|------|------|------|
| `/kalender`, `/activiteiten/<id>`, `/profiel` | 200 | 200 | 200 |
| `/activiteiten/nieuw`, `/vakanties`, `/evenementen`, `/feestdagen`, `/vaste-activiteiten`, `/planningslog` | 403 | 200 | 200 |
| `/wekelijkse-tochten`, `/gebruikers`, `/log`, `/status`, `/status.json` | 403 | 403 | 200 |

## G. Sessies en Profiel

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| G1 | Bram voegt in Profiel een wachtwoord met authenticator-app toe. | "Je wachtwoord met authenticator-app is toegevoegd." | [ ] |
| G2 | Log Bram met wachtwoord en de volgende code in bij het vierde profiel. Trek in het eerste het wachtwoord in. | "De inlogmethode is ingetrokken. Andere sessies van dit account zijn beëindigd." Het vierde profiel gaat bij de volgende klik naar `/inloggen`; het eerste blijft ingelogd en toont geen intrekknop meer, wel: "Dit is je enige inlogmethode en die kun je niet intrekken. Voeg eerst een andere toe." | [ ] |
| G3 | Bekijk in de DevTools de cookie `session`. | `HttpOnly` aan, `SameSite` Lax, `Secure` uit op http. | [ ] |
| G4 | Kopieer de waarde, log uit, druk op Terug en plak de waarde terug. | Terug toont `/inloggen`. Met de teruggeplaatste cookie ben je nog ingelogd (ADR-001: uitloggen wist alleen deze cookie). | [ ] |
| G5 | Wacht tot Bram's inlog 10 minuten oud is. Open Profiel. | "Je inlog is ouder dan 10 minuten. Log opnieuw in om een methode toe te voegen of in te trekken." **Opnieuw inloggen** brengt je terug in Profiel. | [ ] |
| G6 | Wacht weer 10 minuten (doe intussen H). Maak Kees bewerker. | Eerst `/inloggen` ("Je inlog is ouder dan 10 minuten. Log opnieuw in om de handeling af te ronden."), dan **Handeling afronden**. **Uitvoeren** geeft "De rol is gewijzigd." Zet Kees terug. | [ ] |

## H. CSRF

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| H1 | Haal `csrf_token` uit het verzoek van F4 en verstuur het als Bram naar `/gebruikers/uitnodigen` en `/inloggen`. | Beide 400: "Het formulier was te lang open of de sessie is verlopen. Probeer het opnieuw." Geen nieuw account, geen logregel. | [ ] |

## I. TOTP_SLEUTEL

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| I1 | Raakt `.env`: bewaar `TOTP_SLEUTEL`, zet een andere geldige sleutel (zie `lokaal-starten.md`), draai `docker compose -f compose.dev.yml up -d web` en open `/status` als Bram. | "2 accounts hebben een TOTP-geheim dat niet past bij de huidige TOTP_SLEUTEL." Geen namen. | [ ] |
| I2 | Log Wies één keer in. Zet de oude sleutel terug, start `web` opnieuw en log haar in met de volgende code. | Eerst de melding van A5, geen foutpagina. Daarna is de waarschuwing weg en kan Wies inloggen. | [ ] |

## J. Log

| Stap | Handeling | Verwacht | Uitkomst |
|------|-----------|----------|----------|
| J1 | Bram leest **Log**. | Elke geslaagde accounthandeling staat erin (uitgenodigd, ingelogd met de juiste methode, vergrendeld, rol gewijzigd, geblokkeerd, gedeblokkeerd, hersteld, verwijderd, methode toegevoegd of ingetrokken), bij C1 met actor `cli`. Geen foute pogingen, wachtwoord, code, link of sleutel. | [ ] |

## De uitkomst vastleggen

Zet de uitkomst als commentaar in #31: per blok het aantal stappen ok en de nummers van de afwijkingen. Maak per afwijking een eigen issue met label `bug` en één ernstlabel: `ernst:hoog`, `ernst:middel` of `ernst:laag`. Noem de stap en wat je zag, zonder wachtwoorden, tokens of serverpaden. `ernst:hoog` blokkeert M2-11 (#11) tot het is opgelost.

## Wijzigingslog

| Versie | Datum | Wijziging |
|--------|-------|-----------|
| v0.1.0 | 2026-12-24 | Eerste versie, voor #31 (M2-10) |
