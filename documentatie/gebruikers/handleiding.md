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

Elk account heeft één rol. De beheerder wijst de rol toe (volgt met M1-05); een wijziging geldt bij je volgende klik, je hoeft niet opnieuw in te loggen. Een pagina die niet bij je rol hoort, toont de melding dat je hier geen rechten voor hebt.

| Handeling | Kijker | Bewerker | Beheerder |
|-----------|--------|----------|-----------|
| Inloggen, de startpagina openen en uitloggen | ja | ja | ja |
| Kalender, lijst met mogelijkheden en dashboard bekijken | ja | ja | ja |
| Eigen inlogmethodes beheren in Profiel | ja | ja | ja |
| Activiteiten plannen en wijzigen, vaste activiteiten, evenementen en vakanties aanpassen | nee | ja | ja |
| Planningslog bekijken | nee | ja | ja |
| Wekelijkse tochten instellen, concepten naar WordPress zetten | nee | nee | ja |
| Accounts, tokens, technisch log en status | nee | nee | ja |

Nu werkt alleen de eerste regel: de startpagina en uitloggen. De kalender, Profiel en de andere onderdelen volgen met latere stories (Profiel met M1-06, accounts met M1-05, status met M1-08); een onderdeel is voor bewerkers en kijkers pas open als het bewust voor hun rol is vrijgegeven.

**Gaat het mis?**

| Melding | Wat te doen |
|---------|-------------|
| Inloggen is mislukt | Controleer naam, wachtwoord en code. De melding noemt niet welk van de drie fout is. |
| Na vijf fouten geblokkeerd | Wacht 15 minuten. Het account is dan geblokkeerd, ook met de juiste gegevens. |
| Geen rechten voor deze pagina | Je rol mag dit niet. Vraag een beheerder om een andere rol als je dit nodig hebt (rol wijzigen volgt met M1-05). |
| Telefoon kwijt | Vraag een beheerder om een herstellink. Die functie komt in een volgende versie. |
