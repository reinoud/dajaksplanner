"""De integratiecontainer (ADR-011, ADR-012, ADR-017): leest één extern systeem en geeft het door aan de API.

Alleen de standaardbibliotheek, geen applicatiecode, geen databaserol. `BRON` kiest wat hij leest; elke bron
is een module met `lees(url, vandaag)`. De container volgt geen omleidingen, wacht hooguit 20 seconden en
leest hooguit 20 MB per antwoord.
"""
