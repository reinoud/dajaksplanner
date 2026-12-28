"""Planregels: zuivere datumregels voor de planner (ADR-016).

Alleen de standaardbibliotheek; geen database, geen Flask, geen module van `app`. Invoer zijn
datums, getallen en bevroren dataclasses, uitvoer zijn datums of dataclasses. Weekdagen zijn getallen
(`MA` is 0 tot `ZO` is 6). Ongeldige invoer geeft een `ValueError`.

Contract per functie (aanroepers: M2-06 worker en feestdagen, M2-07 taak `ideeen`, M2-09 waarschuwingen, ook het formulier en de kalender)

- `feestdagen(jaar) -> list[Feestdag]`: naam en datum, op datum. De worker slaat ze op.
- `lange_weekenden(jaar) -> list[Periode]`: Pasen, Koningsdag, Hemelvaart, Pinksteren.
- `maanddag(jaar, maand, weekdag, n) -> date`: de n-de (1 tot en met 4) of laatste (-1) weekdag.
- `relatief(basis, dagen, weekdag=None) -> date`: dagen na of voor een andere datum, eventueel naar
  de eerstvolgende weekdag op of na die dag. De aanroeper rekent de basis eerst uit: de andere activiteit,
  of `tijdwissel`.
- `tijdwissel(jaar, wissel) -> date`: de eerste dag van de `zomertijd` (laatste zondag van maart) of de
  `wintertijd` (laatste zondag van oktober). Zo vallen 'de zaterdag ervoor' (`relatief` met -1) en de
  laatste zaterdag van de maand niet altijd samen, zoals in 2029 en 2035.
- `reeks(begin, weekdag, aantal, stap_weken=1, dicht=()) -> list[date]`: met `dicht` (vakanties en
  lange weekenden als `Periode`) schuift elke datum per week op tot een vrije dag.
- `eerste_vrije_dag(dag, dicht, bezet=()) -> date`: hetzelfde voor één datum (maanddag, relatief).
- `eigen_datum(jaar, datums) -> date | None`: de vorm `datum`; None betekent geen idee.
- `lessen(begin, variant) -> list[date]`: vier lessen van een cursus of training, nooit geschoven;
  variant `zaterdag` of `woensdag`. `CURSUSTIJDEN` geeft de tijden van een cursus.
- `tocht_datums(weekdag, periode, van, tot) -> list[date]`: periode `hele_jaar` of `zomertijd`.
- `is_zomertijd(dag) -> bool`: zomertijd van Europe/Amsterdam (`zoneinfo`; het image heeft tzdata).
- `waarschuwingen_van(plan, context) -> list[Waarschuwing]`: W1 tot en met W8 voor één activiteit
  (`Plan`), getoetst tegen de vakanties, evenementen, wekelijkse tochten en andere activiteiten van
  de `Context`. Zie `waarschuwingen.py`.

- `voorstellen(plan, context, vanaf) -> list[Voorstel]`: hooguit drie andere datums voor een idee, zes weken
  voor en na de oude datum, zonder vakantie, lang weekend of waarschuwing, met een reden. Zie `voorstellen.py`.
- `vrij(plan, context, vanaf) -> bool`: of een plan aan de voorwaarden van een voorstel voldoet (M3-07).

`dicht` is de lijst die de aanroeper uit de database haalt: vakanties plus `lange_weekenden` van elk
jaar dat de datums raken. Overslaan is aan de aanroeper per vaste activiteit; deze laag past het alleen
toe als `dicht` is meegegeven.
"""

from .kalender import (
    DI,
    DO,
    MA,
    VR,
    WO,
    ZA,
    ZO,
    Feestdag,
    Periode,
    feestdagen,
    koningsdag,
    lange_weekenden,
    pasen,
)
from .lessen import AANTAL_LESSEN, CURSUSTIJDEN, LESSOORTEN, VARIANTEN, lessen
from .tochten import PERIODEN, TIJDWISSELS, is_zomertijd, tijdwissel, tocht_datums
from .voorstellen import AANTAL_VOORSTELLEN, VENSTER_DAGEN, Voorstel, voorstellen, vrij
from .vormen import eerste_vrije_dag, eigen_datum, maanddag, reeks, relatief
from .waarschuwingen import Context, Evenement, Plan, Tocht, Waarschuwing, waarschuwingen_van

__all__ = [
    "AANTAL_LESSEN", "AANTAL_VOORSTELLEN", "CURSUSTIJDEN", "DI", "DO", "LESSOORTEN", "MA", "PERIODEN", "TIJDWISSELS", "VARIANTEN", "VENSTER_DAGEN", "VR",
    "WO", "ZA", "ZO", "Context", "Evenement", "Feestdag", "Periode", "Plan", "Tocht", "Voorstel", "Waarschuwing",
    "eerste_vrije_dag", "eigen_datum", "feestdagen", "is_zomertijd", "koningsdag", "lange_weekenden",
    "lessen", "maanddag", "pasen", "reeks", "relatief", "tijdwissel", "tocht_datums", "voorstellen", "vrij", "waarschuwingen_van",
]  # fmt: skip
