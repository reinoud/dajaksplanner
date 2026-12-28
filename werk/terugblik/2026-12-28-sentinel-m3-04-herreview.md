# Terugblik Sentinel, herreview M3-04 (issue #46)

Datum: 2026-12-28. Taak: herreview van de vier hersteltoevoegingen, met drie mutanten.

## Wat ging goed
- Basis 115 passed (test_herrekenen.py en test_vaste_gegevens.py, 0 skipped). Alle drie de mutanten gedood.
- De opdracht noemde per mutant de test die moest falen; dat maakte de uitkomst eenduidig.

## Wat kon beter
- Mutanten via een plugin bleken fragiel: `ACTIES` en de views leggen functiereferenties vast bij het laden, en `vang_tegelijk` registreert een geneste functie. Twee mislukte rondes (mutant leek te overleven) kostten ongeveer tien minuten.
- `web.py` leidt het pad van `alembic.ini` af uit `__file__`; een kopie in de scratchpad brak daarop.

## Wat deed ik zelf goed
- Een overlevende mutant eerst als testbewijs wantrouwd: eerst gecontroleerd of de mutant echt geladen was, voordat ik een gat in de tests meldde.

## Wat heb ik onderweg verbeterd
- Plugin wisselt `__code__` van de bestaande functie (en van de geneste handler via gc) in plaats van de verwijzing te vervangen. Pad in de kopie van `web.py` vastgezet.

## Structureel beter in de opdracht
- Zet in de opdracht: "Mutanten wissel je met `func.__code__ = mutant.func.__code__`, niet door de verwijzing te vervangen; voor een geneste functie zoek je het functie-object via gc. Een mutant die overleeft, is pas een gat in de tests als een print bewijst dat hij geladen is."
- Zet in de opdracht: "Gebruik `./script.sh arg1 arg2` in bash; in zsh splitst `$x` niet."
