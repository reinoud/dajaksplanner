"""Unittests op de waarschuwingen W1 tot en met W8 (M2-09, ADR-016): geen database, geen app.

Voor elke waarschuwing een geval dat haar geeft, een dat haar niet geeft en een grensgeval. Namen en
datums zijn verzonnen. In 2027 loopt Pasen van vrijdag 26 tot en met maandag 29 maart.
"""

from datetime import date, time
from types import SimpleNamespace

import pytest

from app.domein.waarschuwingen import plan_van
from app.planregels import (
    Context,
    Evenement,
    Periode,
    Plan,
    Tocht,
    lange_weekenden,
    waarschuwingen_van,
)

d = date.fromisoformat
# De laatste vakantie ligt ver weg, zodat W7 niet meedoet tenzij een test dat wil.
PAUZE = Periode("Najaarspauze", d("2028-10-01"), d("2028-10-08"))
BASIS = Context(vakanties=(PAUZE,))


def plan(soort="overig", datum="2027-03-10", einddatum=None, id=1, **kw):
    return Plan(id, kw.pop("naam", "Proef"), soort, d(datum), d(einddatum or datum), **kw)


def codes(p, context=BASIS):
    return [w.code for w in waarschuwingen_van(p, context)]


def met(**kw):
    return Context(**{"vakanties": (PAUZE,), **kw})


# W1


def test_w1_open_dag_tijdens_een_evenement_noemt_het_evenement():
    context = met(evenementen=(Evenement("Havenfeest", d("2027-06-05"), d("2027-06-06")),))
    [w] = waarschuwingen_van(plan("open_dag", "2027-06-06"), context)
    assert (w.code, w.tekst) == ("W1", "Open dag tijdens het evenement Havenfeest.")


def test_w1_bij_een_geschat_evenement_staat_geschat_in_de_tekst():
    context = met(evenementen=(Evenement("Havenfeest", d("2027-06-05"), d("2027-06-06"), False),))
    [w] = waarschuwingen_van(plan("open_dag", "2027-06-05"), context)
    assert "Havenfeest (geschat)" in w.tekst


@pytest.mark.parametrize("dag", ["2027-06-04", "2027-06-07"])
def test_w1_geeft_niets_net_voor_en_na_het_evenement(dag):
    context = met(evenementen=(Evenement("Havenfeest", d("2027-06-05"), d("2027-06-06")),))
    assert "W1" not in codes(plan("open_dag", dag), context)


def test_w1_geldt_alleen_voor_een_open_dag():
    context = met(evenementen=(Evenement("Havenfeest", d("2027-06-05"), d("2027-06-06")),))
    assert "W1" not in codes(plan("overig", "2027-06-05"), context)


def test_w1_open_dag_in_een_vakantie_of_een_lang_weekend():
    context = met(vakanties=(PAUZE, Periode("Zomerpauze", d("2027-07-03"), d("2027-09-05"))))
    assert "W1" in codes(plan("open_dag", "2027-07-03"), context)
    assert "W1" in codes(plan("open_dag", "2027-03-29"), context)  # tweede paasdag
    assert "W1" not in codes(plan("open_dag", "2027-03-30"), context)


# W2


def test_w2_gevorderdencursus_en_training_in_dezelfde_week_krijgen_het_allebei():
    cursus = plan("cursus_gevorderden", "2027-03-06", id=1, variant="zaterdag", naam="Eskimorol")
    training = plan("training", "2027-03-02", id=2, naam="Zwembad")
    context = met(anderen=(cursus, training))
    # De cursus heeft vier lessen; alleen de les van 6 maart valt in de week van de training.
    [w] = [w for w in waarschuwingen_van(cursus, context) if w.code == "W2"]
    assert w.dag == d("2027-03-06") and "Zwembad" in w.tekst
    [v] = [w for w in waarschuwingen_van(training, context) if w.code == "W2"]
    assert "Eskimorol" in v.tekst and v.dag is None


def test_w2_geldt_ook_voor_een_techniektraining():
    cursus = plan("cursus_gevorderden", "2027-03-06", id=1, variant="zaterdag")
    tt = plan("techniektraining", "2027-03-03", id=2)
    assert "W2" in codes(tt, met(anderen=(cursus, tt)))


def test_w2_een_beginnerscursus_mag_wel_samen_met_een_training():
    cursus = plan("cursus_beginners", "2027-03-06", id=1, variant="zaterdag")
    training = plan("training", "2027-03-02", id=2)
    context = met(anderen=(cursus, training))
    assert "W2" not in codes(cursus, context) and "W2" not in codes(training, context)


@pytest.mark.parametrize(
    ("training", "verwacht"),
    [("2027-03-01", True), ("2027-02-28", False), ("2027-03-08", False)],
    ids=["maandag zelfde week", "zondag week ervoor", "maandag week erna"],
)
def test_w2_een_week_loopt_van_maandag_tot_en_met_zondag(training, verwacht):
    # De les van zondag 7 maart sluit de week van 1 maart af.
    cursus = plan("cursus_gevorderden", "2027-03-07", id=1, einddatum="2027-03-07")
    t = plan("training", training, id=2)
    assert ("W2" in codes(t, met(anderen=(cursus, t)))) is verwacht


def test_w2_een_activiteit_botst_niet_met_zichzelf_maar_wel_met_elke_andere_status():
    cursus = plan("cursus_gevorderden", "2027-03-10", id=1)
    assert "W2" not in codes(cursus, met(anderen=(cursus,)))
    # `Plan` kent geen status: een klaar, concept of gepubliceerde training telt dus mee.
    assert "W2" in codes(cursus, met(anderen=(cursus, plan("training", "2027-03-11", id=2))))


# W3


def test_w3_cursus_en_open_dag_op_dezelfde_dag_krijgen_het_allebei():
    cursus = plan("cursus_beginners", "2027-03-06", id=1, variant="zaterdag", naam="Kennis")
    open_dag = plan("open_dag", "2027-03-13", id=2, naam="Open haven")
    context = met(anderen=(cursus, open_dag))
    [w] = [w for w in waarschuwingen_van(cursus, context) if w.code == "W3"]
    assert w.dag == d("2027-03-13") and "Open haven" in w.tekst
    [v] = [w for w in waarschuwingen_van(open_dag, context) if w.code == "W3"]
    assert "Kennis" in v.tekst


def test_w3_een_dag_ernaast_of_een_training_geeft_niets():
    cursus = plan("cursus_beginners", "2027-03-06", id=1, variant="zaterdag")
    context = met(
        anderen=(cursus, plan("open_dag", "2027-03-14", id=2), plan("open_dag", "2027-03-12", id=3))
    )
    assert "W3" not in codes(cursus, context)
    training = plan("training", "2027-03-06", id=4, variant="zaterdag")
    open_dag = plan("open_dag", "2027-03-06", id=5)
    context = met(anderen=(training, open_dag))
    assert "W3" not in codes(training, context)
    assert "W3" not in codes(open_dag, context)


def test_w3_een_open_dag_van_meer_dagen_botst_op_elke_dag():
    cursus = plan("cursus_gevorderden", "2027-03-06", id=1, variant="zaterdag")
    open_dag = plan("open_dag", "2027-03-12", "2027-03-14", id=2)
    assert [
        (w.code, w.dag)
        for w in waarschuwingen_van(open_dag, met(anderen=(cursus, open_dag)))
        if w.code == "W3"
    ] == [("W3", d("2027-03-13"))]


# W4


@pytest.mark.parametrize(
    ("dag", "verwacht"),
    [
        ("2027-12-23", False),
        ("2027-12-24", True),
        ("2027-12-31", True),
        ("2028-01-01", True),
        ("2028-01-02", False),
    ],
)
def test_w4_de_week_van_kerst_loopt_van_24_december_tot_en_met_1_januari(dag, verwacht):
    assert ("W4" in codes(plan(datum=dag))) is verwacht


def test_w4_een_activiteit_van_meer_dagen_krijgt_het_op_elke_dag_in_de_kerstweek():
    ws = [
        w
        for w in waarschuwingen_van(plan(datum="2027-12-22", einddatum="2027-12-25"), BASIS)
        if w.code == "W4"
    ]
    assert [w.dag for w in ws] == [d("2027-12-24"), d("2027-12-25")]


# W5


def test_w5_techniektraining_op_vrijdag():
    assert "W5" in codes(plan("techniektraining", "2027-03-05"))  # vrijdag
    assert "W5" not in codes(plan("techniektraining", "2027-03-04"))  # donderdag
    assert "W5" not in codes(plan("techniektraining", "2027-03-06"))  # zaterdag
    assert "W5" not in codes(plan("training", "2027-03-05"))


# W6


def test_w6_datum_in_een_vakantie_of_lang_weekend_met_beide_grenzen():
    context = met(vakanties=(PAUZE, Periode("Zomerpauze", d("2027-07-03"), d("2027-09-05"))))
    for dag, verwacht in [("2027-07-02", False), ("2027-07-03", True), ("2027-09-05", True), ("2027-09-06", False),
                          ("2027-03-26", True), ("2027-03-29", True), ("2027-03-30", False)]:  # fmt: skip
        assert ("W6" in codes(plan(datum=dag), context)) is verwacht, dag


def test_w6_vervalt_alleen_als_de_aanroeper_dat_zegt():
    zomer = met(vakanties=(Periode("Zomerpauze", d("2027-07-03"), d("2027-09-05")),))
    assert "W6" in codes(plan(datum="2027-07-10"), zomer)
    assert "W6" not in codes(plan(datum="2027-07-10", w6=False), zomer)


def test_w6_een_les_in_een_vakantie_krijgt_het_met_de_dag_van_die_les():
    p = plan("cursus_beginners", "2027-06-26", variant="zaterdag")  # lessen 26-6, 3-7, 10-7, 17-7
    zomer = met(vakanties=(Periode("Zomerpauze", d("2027-07-03"), d("2027-09-05")),))
    ws = [w for w in waarschuwingen_van(p, zomer) if w.code == "W6"]
    assert [w.dag for w in ws] == [d("2027-07-03"), d("2027-07-10"), d("2027-07-17")]


# W7


def test_w7_zonder_bekende_vakanties_en_na_de_laatste_vakantie():
    assert "W7" in codes(plan(), Context())
    assert "W7" in codes(plan(datum="2028-10-09"), BASIS)


def test_w7_op_de_laatste_dag_van_de_laatste_vakantie_nog_niet():
    assert "W7" not in codes(plan(datum="2028-10-08"), BASIS)
    assert "W7" not in codes(plan(datum="2027-03-10"), BASIS)


def test_w7_een_les_na_de_laatste_vakantie_krijgt_het_per_les():
    p = plan("cursus_beginners", "2028-09-30", variant="zaterdag")  # 30-9, 7-10, 14-10, 21-10
    ws = [w for w in waarschuwingen_van(p, BASIS) if w.code == "W7"]
    assert [w.dag for w in ws] == [d("2028-10-14"), d("2028-10-21")]


# W8


TOCHT = Tocht("Dinsdagtocht", 1, time(19), time(21), "hele_jaar")  # 2027-03-09 is een dinsdag


@pytest.mark.parametrize(
    ("begin", "eind", "verwacht"),
    [
        ("20:00", "22:00", True),
        ("18:00", "19:30", True),
        ("19:30", "20:00", True),
        ("17:00", "19:00", False),
        ("21:00", "22:00", False),
        ("21:01", "22:00", False),
    ],
)
def test_w8_overlap_in_tijd_op_de_dag_van_de_tocht_met_de_grenzen(begin, eind, verwacht):
    p = plan(datum="2027-03-09", begin=time.fromisoformat(begin), eind=time.fromisoformat(eind))
    assert ("W8" in codes(p, met(tochten=(TOCHT,)))) is verwacht


def test_w8_een_activiteit_zonder_tijd_telt_als_hele_dag():
    assert "W8" in codes(plan(datum="2027-03-09"), met(tochten=(TOCHT,)))
    assert "W8" not in codes(plan(datum="2027-03-10"), met(tochten=(TOCHT,)))


def test_w8_een_activiteit_van_meer_dagen_telt_op_elke_dag_als_hele_dag_ook_met_tijden():
    p = plan(datum="2027-03-08", einddatum="2027-03-10", begin=time(9), eind=time(10))
    ws = [w for w in waarschuwingen_van(p, met(tochten=(TOCHT,))) if w.code == "W8"]
    assert [w.dag for w in ws] == [d("2027-03-09")]


def test_w8_een_les_gebruikt_haar_eigen_tijd_per_les():
    tocht = Tocht("Zaterdagtocht", 5, time(10), time(12), "hele_jaar")
    ochtend = plan(
        "cursus_beginners", "2027-03-06", variant="zaterdag", begin=time(9), eind=time(12)
    )
    middag = plan(
        "cursus_beginners", "2027-03-06", variant="zaterdag", begin=time(13), eind=time(15)
    )
    ws = [w for w in waarschuwingen_van(ochtend, met(tochten=(tocht,))) if w.code == "W8"]
    assert [w.dag for w in ws] == [
        d("2027-03-06"),
        d("2027-03-13"),
        d("2027-03-20"),
        d("2027-03-27"),
    ]
    assert "W8" not in codes(middag, met(tochten=(tocht,)))


def test_w8_een_tocht_van_de_zomertijd_geldt_niet_in_de_winter():
    tocht = Tocht("Zomeravond", 1, time(19), time(21), "zomertijd")
    assert "W8" not in codes(plan(datum="2027-03-09"), met(tochten=(tocht,)))  # winter
    assert "W8" in codes(plan(datum="2027-06-08"), met(tochten=(tocht,)))  # dinsdag in de zomer


# Jaren: elk jaar in de kalender (overlay §7)

JAREN = range(2025, 2036)


@pytest.mark.parametrize("jaar", JAREN)
def test_per_jaar_w4_en_w6_en_w1_op_de_grenzen_van_de_lange_weekenden(jaar):
    for periode in lange_weekenden(jaar):
        for dag in (periode.van, periode.tot):
            assert "W6" in codes(plan(datum=dag.isoformat())), (jaar, periode.naam, dag)
            assert "W1" in codes(plan("open_dag", dag.isoformat())), (jaar, periode.naam, dag)
    # Pasen valt op zijn vroegst op 22 maart: 4 maart is nooit een lang weekend.
    assert "W6" not in codes(plan(datum=f"{jaar}-03-04"))
    assert "W4" in codes(plan(datum=f"{jaar}-12-24")) and "W4" in codes(plan(datum=f"{jaar}-01-01"))
    assert "W4" not in codes(plan(datum=f"{jaar}-12-23")) and "W4" not in codes(
        plan(datum=f"{jaar}-01-02")
    )


# De uitzondering op W6 in de domeinlaag: elke voorwaarde apart (review sentinel M2-09).
_VASTE = {"overslaan": False, "vorm": "maanddag"}
_ACTIVITEIT = {"eigen_datum": False, "soort": "overig"}


@pytest.mark.parametrize(
    "vaste, activiteit, w6",
    [
        (_VASTE, _ACTIVITEIT, False),
        (None, _ACTIVITEIT, True),
        ({**_VASTE, "overslaan": True}, _ACTIVITEIT, True),
        ({**_VASTE, "vorm": "datum"}, _ACTIVITEIT, True),
        (_VASTE, {**_ACTIVITEIT, "eigen_datum": True}, True),
        (_VASTE, {**_ACTIVITEIT, "soort": "cursus_beginners"}, True),
        (_VASTE, {**_ACTIVITEIT, "soort": "training"}, True),
    ],
)
def test_plan_van_zet_w6_uit_alleen_bij_een_vaste_activiteit_die_niet_overslaat(
    vaste, activiteit, w6
):
    a = SimpleNamespace(
        id=1,
        naam="Proef",
        datum=d("2027-03-10"),
        einddatum=d("2027-03-10"),
        begin=None,
        eind=None,
        variant="zaterdag",
        **activiteit,
    )
    assert plan_van(a, vaste and SimpleNamespace(**vaste)).w6 is w6
