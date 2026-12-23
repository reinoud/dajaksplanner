# Handleiding jaarplanner

Deze handleiding is voor beheerders, bewerkers en kijkers van de jaarplanner. Ze groeit mee met de applicatie: elk onderdeel komt erbij zodra het gebouwd is.

Wat de planner gaat doen, staat in de `README.md` in de root. Wat er nu werkt, staat hieronder.

## Account instellen en inloggen

Een beheerder maakt je account aan en geeft je een link. De link werkt één keer en 24 uur. Je hebt een authenticator-app nodig op je telefoon, zoals Google Authenticator of Microsoft Authenticator.

**Account instellen**

1. Open de link.
2. Kies een wachtwoord van minstens 12 tekens. Het mag niet gelijk zijn aan je naam.
3. Scan de QR-code met de app. Lukt dat niet, typ dan de sleutel onder de QR-code in de app.
4. Typ de code van zes cijfers uit de app en kies **Account instellen**.

Daarna ben je ingelogd. Meldt de pagina dat de link ongeldig, verlopen of al gebruikt is, vraag dan een beheerder om een nieuwe link.

**Inloggen en uitloggen**

Open de planner, vul je naam, wachtwoord en de code uit de app in en kies **Inloggen**. Een code werkt één keer: wacht op de volgende code als je net bent ingelogd. Je blijft maximaal 12 uur ingelogd. Kies rechtsboven **Uitloggen** als je klaar bent.

## Wat mag welke rol

Elk account heeft één rol. De beheerder wijst de rol toe (zie Accounts beheren); een wijziging geldt bij je volgende klik, je hoeft niet opnieuw in te loggen. Een pagina die niet bij je rol hoort, toont de melding dat je hier geen rechten voor hebt.

| Handeling | Kijker | Bewerker | Beheerder |
|-----------|--------|----------|-----------|
| Inloggen, de startpagina openen en uitloggen | ja | ja | ja |
| Kalender, lijst met mogelijkheden en dashboard bekijken | ja | ja | ja |
| Eigen inlogmethodes beheren in Profiel | ja | ja | ja |
| Activiteiten plannen en wijzigen, vaste activiteiten, evenementen en vakanties aanpassen | nee | ja | ja |
| Planningslog bekijken | nee | ja | ja |
| Wekelijkse tochten instellen, concepten naar WordPress zetten | nee | nee | ja |
| Accounts, tokens, technisch log en status | nee | nee | ja |

Nu werken de startpagina en uitloggen voor iedereen, en Accounts, het technische log en de status voor de beheerder (`documentatie/beheer/log-en-status.md`). De kalender, Profiel en de andere onderdelen volgen met latere stories (Profiel met M1-06); een onderdeel is voor bewerkers en kijkers pas open als het bewust voor hun rol is vrijgegeven.

## Accounts beheren (beheerders)

Alleen een beheerder ziet de link **Accounts** bovenaan en kan het scherm openen. Het toont alle accounts met rol en status: **Actief**, **Wacht op instellen** (de uitnodiging is nog niet gebruikt) of **Geblokkeerd**.

**Een handeling vraagt een recente inlog.** Uitnodigen, een rol wijzigen, blokkeren, deblokkeren, verwijderen en herstellen werken alleen als je inlog niet ouder is dan 10 minuten. Is hij ouder, dan stuurt de planner je naar het inlogscherm. Na het inloggen toont de planner de handeling die je wilde doen. Kies **Uitvoeren** om haar af te ronden, of **Annuleren**. Open je het scherm Accounts opnieuw, of wacht je langer dan 10 minuten, dan vervalt de handeling.

**Uitnodigen.** Vul de naam in, kies een rol (er is geen voorkeur) en kies **Uitnodigen**. De planner toont één link. Die staat maar één keer op het scherm: kopieer hem en geef hem persoonlijk door. De link werkt één keer en 24 uur. Een nieuwe link voor dezelfde persoon vervangt de vorige. Heeft een naam al een account met inlogmethode, dan weigert de planner en gebruik je **Herstellen**.

**Rol wijzigen.** Kies in de rij van het account een rol en kies **Rol wijzigen**. De wijziging geldt bij de volgende klik van dat account, zonder nieuwe inlog.

**Blokkeren en deblokkeren.** Een geblokkeerd account kan niet inloggen en zijn lopende sessie eindigt bij de volgende klik. Wie probeert in te loggen, krijgt dezelfde melding als bij een fout wachtwoord. Een openstaande uitnodiging vervalt. **Deblokkeren** heft de blokkade op; het account houdt zijn wachtwoord en authenticator-app.

**Herstellen.** Kies **Herstellen** in de rij van een actief account en bevestig met **Herstellink maken voor ...**. Het wachtwoord en de authenticator-app van dat account werken daarna niet meer en lopende sessies eindigen. De planner toont één link die werkt als een uitnodiging: de gebruiker kiest een nieuw wachtwoord en koppelt een authenticator-app. De rol blijft zoals hij was. Passkeys van het account worden bij herstel straks ook ingetrokken (volgt met M1-06). Een geblokkeerd account herstel je pas na deblokkeren.

**Verwijderen.** Kies **Verwijderen** en bevestig. Het account verdwijnt definitief. Zijn naam blijft in het technische log.

**Wat niet kan.**

- Je blokkeert, verwijdert of herstelt je eigen account niet. Vraag dat aan een andere beheerder.
- Je wijzigt de rol van het laatste actieve beheerdersaccount dat kan inloggen niet. Maak eerst een andere beheerder en laat die zijn account instellen: een beheerder zonder ingestelde inlogmethode telt niet mee.
- Maak je jezelf bewerker terwijl er een andere beheerder is, dan geldt dat direct: je hebt de beheerpagina's bij je volgende klik niet meer.

Elke handeling staat in het technische log (link **Log** bovenaan), met wie het deed en bij welk account. Kan geen beheerder meer inloggen, dan herstelt iemand met servertoegang een beheerder (`documentatie/beheer/installatie.md`).

**Gaat het mis?**

| Melding | Wat te doen |
|---------|-------------|
| Inloggen is mislukt | Controleer naam, wachtwoord en code. De melding noemt niet welk van de drie fout is. |
| Na vijf fouten geblokkeerd | Wacht 15 minuten. Het account is dan geblokkeerd, ook met de juiste gegevens. |
| Geen rechten voor deze pagina | Je rol mag dit niet. Vraag een beheerder om een andere rol als je dit nodig hebt. |
| Telefoon kwijt | Vraag een beheerder om een herstellink (zie Accounts beheren). Je wachtwoord en je oude authenticator-app werken dan niet meer; je stelt je account opnieuw in. |
| Account geblokkeerd | Inloggen geeft dezelfde melding als bij een fout wachtwoord. Vraag een beheerder of je account is geblokkeerd. |
