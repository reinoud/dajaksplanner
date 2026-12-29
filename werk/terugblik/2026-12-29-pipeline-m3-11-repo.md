# Terugblik: pipeline, stap A van M3-11 (repositorydeel)

Datum: 2026-12-29. Taak: U1 tot en met U4 van `werk/uitrol/2026-12-29-draaiboek-m3-11.md`.

## Wat ging goed

- De opdracht noemde per punt de controle (config zonder profiel, geen `build`, DNS en glibc). Daardoor was elk punt in één keer te toetsen.
- De meting van de piek (580 MB, Python 3.14 in het echte basisimage, `vraag` plus `json.loads`) gaf een onderbouwde grens.

## Wat kon beter

- De eerste bulkopdracht werd tien minuten vastgehouden door de permissiecontrole omdat er een `rm -r` in zat. Ik had de scratchpad-kopie direct moeten gebruiken.
- De opdracht noemde `werk/traefik-proeven.md`; dat bestand bestaat in de worktree niet (buiten git). Ik heb de proef uit `tests/proxy/draai.sh` en de botenloods-installatie gehaald.

## Wat deed je zelf goed

- Geen `secrets/` in de worktree gelaten: de config met profiel is in een scratchpadkopie gecontroleerd.
- Ook `tokens.md` en `lokaal-starten.md` bijgewerkt, waar "volgt met M3-11" stond. De gebruikershandleiding laat ik staan: die zin is gebruikerstekst en klopt tot de uitrol.

## Wat heb je onderweg verbeterd

- De eerste-lezingsopdracht stond eerst midden in de sectie Uit Dordrecht en had `python -I`; met `-I` vindt Python het pakket `integratie` niet. Verplaatst naar het einde en `-I` weggehaald.

## Wat kan structureel beter in de opdracht of de afspraken

- Zet in de opdracht: "Noem bij een meting de worst case die de code toestaat (bijvoorbeeld 20 MB aan `{"a":1}`) en de omgeving waarin je meet."
- Zet in de opdracht: "Noem alle bestanden die 'volgt met M3-11' bevatten; zoek met grep en geef aan welke je mag wijzigen."
- Zet in de afspraken: bij een permissiecontrole die een opdracht vasthoudt, geen `rm` in dezelfde aanroep als de controle.
