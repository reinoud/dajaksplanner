# Terugblik

**Datum:** 2026-12-30
**Taak:** herreview M4-02 (#160), herstel van SEN-01 en AEG-01

## Wat ging goed
De opdracht noemde per mutant de test die moest falen en vroeg om een controlemutant. Daardoor stond het oordeel na één run van vijf mutanten vast.

## Wat kon beter
Elke run van `tests/test_site.py` duurt ongeveer een minuut. De vijf mutanten liepen na elkaar, samen zes minuten.

## Wat deed je zelf goed
Ik haalde de gemuteerde functies uit de `co_consts` van de gecompileerde kopie. Zo hoefde de module niet opnieuw te laden en registreerde de blueprint geen routes dubbel. Eerst draaide er een run zonder mutant als nulmeting (173 geslaagd).

## Wat heb je onderweg zelf verbeterd
De plugin controleert dat elke vervangen tekst precies één keer in de bron staat. Zo kan een mutant niet zonder effect "slagen".

## Wat kan structureel beter in de opdracht of de afspraken
Zet in de opdracht: "Vraag bij een nieuwe weigerregel ook wat er gebeurt met een bekende activiteit waarvan de nieuwe waarde onder die regel valt." Dat geval (een datum die naar buiten het venster verschuift) stond niet in de vragen.
