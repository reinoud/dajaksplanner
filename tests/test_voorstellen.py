"""Voorstellen voor een andere datum (M3-06, ADR-016): de zuivere laag, zonder database.

Alle namen zijn verzonnen. Een vakantie ver weg (oktober 2028) houdt W7 ("nog geen vakanties bekend") uit
de proef. De lange weekenden en feestdagen die in het venster vallen, staan bij elke test genoemd.
"""

from datetime import date, time, timedelta

import pytest

from app.planregels import (
    VENSTER_DAGEN,
    Context,
    Periode,
    Plan,
    Voorstel,
    voorstellen,
    waarschuwingen_van,
)

VERRE_PAUZE = Periode("Verre pauze", date(2028, 10, 1), date(2028, 10, 8))
BEGIN = date(2026, 12, 1)  # de klok van de webtests
ZELFDE = "zelfde weekdag, {} {}, geen botsing"
ZELFDE_LES = "zelfde weekdag, {} {}, alle vier lessen zonder botsing"


def les_plan(soort, datum, variant="zaterdag"):
    return Plan(1, "Proefcursus", soort, datum, datum, variant=variant)


def dag_plan(datum, einddatum=None):
    return Plan(1, "Proefles vlakwater", "overig", datum, einddatum or datum, time(10), time(12))


def context(*vakanties, **rest):
    return Context(vakanties=(*vakanties, VERRE_PAUZE), **rest)


def datums(lijst):
    return [v.datum for v in lijst]


def alles_dicht_behalve(plan, vrij):
    """Een context waarin elke dag rond het venster een vakantie is, op de dagen van `vrij` na."""
    dagen = (plan.datum + timedelta(n) for n in range(-VENSTER_DAGEN - 10, VENSTER_DAGEN + 11))
    return context(*(Periode("Proefpauze", d, d) for d in dagen if d not in vrij))


# 1. Elk jaar van de kalender (2026 tot en met 2028): een idee in een lang weekend of de week van Kerst.


@pytest.mark.parametrize(
    ("oud", "vanaf", "verwacht"),
    [
        # 2026: Pinksteren is za 23 tot en met ma 25 mei. Koningsdag (ma 27 april) staat ver genoeg weg.
        (date(2026, 5, 23), date(2026, 1, 1),
         [(date(2026, 5, 30), ZELFDE.format("een week", "later")),
          (date(2026, 6, 6), ZELFDE.format("twee weken", "later")),
          (date(2026, 5, 9), ZELFDE.format("twee weken", "eerder"))]),
        # Week van Kerst 2026: 24 december tot en met 1 januari (W4). Za 19 december en za 2 januari erbuiten.
        (date(2026, 12, 26), BEGIN,
         [(date(2027, 1, 2), ZELFDE.format("een week", "later")),
          (date(2026, 12, 19), ZELFDE.format("een week", "eerder")),
          (date(2027, 1, 9), ZELFDE.format("twee weken", "later"))]),
        # 2027: Pasen is vr 26 tot en met ma 29 maart.
        (date(2027, 3, 27), BEGIN,
         [(date(2027, 4, 3), ZELFDE.format("een week", "later")),
          (date(2027, 3, 20), ZELFDE.format("een week", "eerder")),
          (date(2027, 4, 10), ZELFDE.format("twee weken", "later"))]),
        # Hemelvaart is do 6 tot en met zo 9 mei, Pinksteren za 15 tot en met ma 17 mei: +7 valt erin.
        (date(2027, 5, 8), BEGIN,
         [(date(2027, 5, 1), ZELFDE.format("een week", "eerder")),
          (date(2027, 5, 22), ZELFDE.format("twee weken", "later")),
          (date(2027, 4, 24), ZELFDE.format("twee weken", "eerder"))]),
        # 2028: Pasen is vr 14 tot en met ma 17 april.
        (date(2028, 4, 15), BEGIN,
         [(date(2028, 4, 22), ZELFDE.format("een week", "later")),
          (date(2028, 4, 8), ZELFDE.format("een week", "eerder")),
          (date(2028, 4, 29), ZELFDE.format("twee weken", "later"))]),
        # Hemelvaart is do 25 tot en met zo 28 mei, Pinksteren za 3 tot en met ma 5 juni: +7 valt erin.
        (date(2028, 5, 27), BEGIN,
         [(date(2028, 5, 20), ZELFDE.format("een week", "eerder")),
          (date(2028, 6, 10), ZELFDE.format("twee weken", "later")),
          (date(2028, 5, 13), ZELFDE.format("twee weken", "eerder"))]),
    ],
)  # fmt: skip
def test_voorstellen_voor_een_idee_in_een_lang_weekend_in_elk_jaar_van_de_kalender(
    oud, vanaf, verwacht
):
    plan = dag_plan(oud)

    assert waarschuwingen_van(plan, context())  # de oude datum botst: W6 of W4
    assert voorstellen(plan, context(), vanaf) == [Voorstel(d, r) for d, r in verwacht]


def test_een_voorstel_valt_ook_buiten_een_vakantie_als_het_idee_zelf_niet_overslaat():
    plan = Plan(1, "Proefles", "overig", date(2027, 3, 27), date(2027, 3, 27), w6=False)
    pauze = Periode("Pauze", date(2027, 4, 3), date(2027, 4, 9))

    assert datums(voorstellen(plan, context(pauze), BEGIN)) == [
        date(2027, 3, 20),
        date(2027, 4, 10),
        date(2027, 3, 13),
    ]  # 3 april valt in de pauze: W6 telt voor een voorstel altijd


# 2. Volgorde: dezelfde weekdag, dan de kleinste afstand, dan de latere datum.


def test_volgorde_is_dezelfde_weekdag_dan_kleinste_afstand_dan_de_latere_datum():
    plan = dag_plan(date(2027, 6, 1))  # een dinsdag
    # Vrij: di 8 juni (zelfde weekdag), za 5 juni (+4) en vr 28 mei (-4): gelijke afstand, de latere eerst.
    vrij = {date(2027, 6, 8), date(2027, 6, 5), date(2027, 5, 28)}

    assert voorstellen(plan, alles_dicht_behalve(plan, vrij), BEGIN) == [
        Voorstel(date(2027, 6, 8), ZELFDE.format("een week", "later")),
        Voorstel(date(2027, 6, 5), "op zaterdag, 4 dagen later, geen botsing"),
        Voorstel(date(2027, 5, 28), "op vrijdag, 4 dagen eerder, geen botsing"),
    ]


def test_een_dag_en_hele_weken_in_de_reden():
    plan = dag_plan(date(2027, 6, 1))
    vrij = {date(2027, 6, 2), date(2027, 5, 31), date(2027, 7, 13)}  # +1, -1 en +6 weken

    assert [v.reden for v in voorstellen(plan, alles_dicht_behalve(plan, vrij), BEGIN)] == [
        ZELFDE.format("zes weken", "later"),
        "op woensdag, een dag later, geen botsing",
        "op maandag, een dag eerder, geen botsing",
    ]


# 3. Het venster, vanaf vandaag en minder dan drie kandidaten.


def test_het_venster_is_zes_weken_voor_en_na_beide_inclusief():
    plan = dag_plan(date(2027, 6, 1))
    # +42 (13 juli) en -42 (20 april) liggen erin; +43 en -43 niet.
    vrij = {date(2027, 7, 13), date(2027, 7, 14), date(2027, 4, 20), date(2027, 4, 19)}

    assert datums(voorstellen(plan, alles_dicht_behalve(plan, vrij), BEGIN)) == [
        date(2027, 7, 13),
        date(2027, 4, 20),
    ]


def test_een_datum_voor_vandaag_wordt_niet_voorgesteld():
    plan = dag_plan(date(2027, 1, 16))  # een zaterdag; vandaag is 10 januari

    assert datums(voorstellen(plan, context(), date(2027, 1, 10))) == [
        date(2027, 1, 23),
        date(2027, 1, 30),
        date(2027, 2, 6),
    ]  # za 9 januari en eerder vallen af


def test_minder_dan_drie_kandidaten_geeft_wat_er_is_en_zonder_kandidaat_een_lege_lijst():
    plan = dag_plan(date(2027, 6, 1))

    assert datums(voorstellen(plan, alles_dicht_behalve(plan, {date(2027, 6, 8)}), BEGIN)) == [
        date(2027, 6, 8)
    ]
    assert voorstellen(plan, alles_dicht_behalve(plan, set()), BEGIN) == []


def test_een_activiteit_van_meer_dagen_toetst_elke_dag_van_het_voorstel():
    plan = dag_plan(date(2027, 6, 1), date(2027, 6, 3))  # di tot en met do
    # Een voorstel op di 8 juni loopt tot do 10 juni, en die dag is dicht. Pinksteren (15 tot en met
    # 17 mei) raakt di 18 mei niet: 18 tot en met 20 mei is vrij.
    pauze = Periode("Pauze", date(2027, 6, 10), date(2027, 6, 10))

    assert datums(voorstellen(plan, context(pauze), BEGIN)) == [
        date(2027, 5, 25),
        date(2027, 6, 15),
        date(2027, 5, 18),
    ]


# 4. Cursus en training: de voorwaarden gelden voor alle vier de lessen en de weekdag van de variant blijft.


def test_een_cursus_toetst_alle_vier_de_lessen():
    plan = les_plan("cursus_beginners", date(2027, 2, 6))  # lessen 6, 13, 20 en 27 februari
    pauze = Periode("Voorjaarspauze", date(2027, 2, 27), date(2027, 2, 27))

    # Beginnen op 13 en 20 februari geeft een les op 27 februari; beginnen op 6 maart niet, maar
    # 30 januari, 23 januari en 16 januari liggen dichterbij.
    assert voorstellen(plan, context(pauze), BEGIN) == [
        Voorstel(date(2027, 1, 30), ZELFDE_LES.format("een week", "eerder")),
        Voorstel(date(2027, 1, 23), ZELFDE_LES.format("twee weken", "eerder")),
        Voorstel(date(2027, 1, 16), ZELFDE_LES.format("drie weken", "eerder")),
    ]


def test_een_cursus_met_een_laatste_les_in_een_lang_weekend_schuift_naar_eerder():
    # Lessen 6, 13, 20 en 27 maart 2027: de laatste les valt in Pasen (vr 26 tot en met ma 29 maart).
    plan = les_plan("cursus_beginners", date(2027, 3, 6))

    assert waarschuwingen_van(plan, context())
    assert datums(voorstellen(plan, context(), BEGIN)) == [
        date(2027, 2, 27),
        date(2027, 2, 20),
        date(2027, 2, 13),
    ]  # +7, +14 en +21 geven nog een les op 27 maart


@pytest.mark.parametrize(
    ("soort", "variant", "datum", "weekdag"),
    [
        ("cursus_beginners", "woensdag", date(2027, 2, 3), 2),
        ("training", "zaterdag", date(2027, 2, 6), 5),
    ],
)
def test_een_cursus_of_training_blijft_op_de_weekdag_van_zijn_variant(
    soort, variant, datum, weekdag
):
    plan = les_plan(soort, datum, variant)
    dagen = (datum + timedelta(n) for n in range(-60, 61))
    # Elke dag van de variant is dicht en de rest vrij: er is geen voorstel.
    dicht = context(*(Periode("Pauze", d, d) for d in dagen if d.weekday() == weekdag))

    assert voorstellen(plan, dicht, BEGIN) == []
    assert {d.weekday() for d in datums(voorstellen(plan, context(), BEGIN))} == {weekdag}


def test_een_training_mijdt_een_gevorderdencursus_in_dezelfde_week_voor_elke_les_en_wijkt_uit():
    # W2. De cursus heeft lessen op 13, 20 en 27 februari en 6 maart; de training begint op 6 februari.
    cursus = Plan(
        2,
        "Proefcursus",
        "cursus_gevorderden",
        date(2027, 2, 13),
        date(2027, 2, 13),
        variant="zaterdag",
    )
    training = les_plan("training", date(2027, 2, 6))

    zonder = voorstellen(training, context(), BEGIN)
    met = voorstellen(training, context(anderen=(cursus,)), BEGIN)

    assert datums(zonder) == [date(2027, 2, 13), date(2027, 1, 30), date(2027, 2, 20)]
    # Vier opvolgende zaterdagen raken de cursus niet: begin op 16, 9 of 2 januari. Beginnen op 13 maart
    # (even ver als 2 januari, en later) geeft een les op 27 maart, in Pasen.
    assert datums(met) == [date(2027, 1, 16), date(2027, 1, 9), date(2027, 1, 2)]
