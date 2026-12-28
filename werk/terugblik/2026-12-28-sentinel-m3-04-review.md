# Terugblik sentinel, review M3-04 (#46, #47)

**Datum:** 2026-12-28
**Taak:** review van de gestagede wijziging voor M3-04 in `dajaks_planner-46`: dekking van de tests, migratie `0017` en mutanten.

## Wat ging goed

De tests waren goed te lezen. Elke race heeft een tweede partij in een eigen app-context en een positieve controle, dus de vragen over de races waren snel te beantwoorden. De gerichte runs duurden 10 tot 20 seconden per mutant, zodat 14 mutanten binnen een paar minuten klaar waren.

## Wat kon beter

Drie van mijn eerste mutanten overleefden door een fout in mijn plugin en niet door een gat in de tests. `vaste_gegevens.ACTIES` en de views van `_maak_views` houden het functieobject vast, en `vang_tegelijk` is al bij het importeren van `app/__init__.py` aangeroepen. Eén eigen mutant (E4) voegde eerst een tweede aanroep toe in plaats van de volgorde om te draaien.

## Wat deed ik zelf goed

Ik draaide de mutanten zonder de worktree aan te raken: de plugin verving alleen de code van de functie. Bij elke overlevende mutant controleerde ik eerst met een mutant die zeker faalt (`raise RuntimeError`) of de mutatie wel actief was. Pas daarna telde ik de mutant als een gat.

## Wat heb ik onderweg verbeterd

De plugin vervangt nu `__code__` van het bestaande functieobject in plaats van de naam in de modules. Zo ziet elke verwijzing de mutant, ook in dicts en closures. Voor `vang_tegelijk` registreert de plugin de handlers op de drie blueprints opnieuw. `app.web` haalt de plugin uit `sys.modules`, omdat `app.web` als attribuut de blueprint `web` is.

## Wat kan structureel beter in de opdracht

Zet in de opdracht: "Vervang in een mutantplugin de code van de functie (`f.__code__`), niet de naam: functies in dicts zoals `ACTIES` en in views worden bij het importeren vastgelegd. Een mutant op `vang_tegelijk` vraagt daarna een nieuwe registratie op de blueprints."
