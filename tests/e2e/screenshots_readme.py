"""Maakt de schermen voor de README opnieuw (`documentatie/afbeeldingen/`), met verzonnen gegevens.

Geen test: de bestandsnaam begint niet met `test_`, dus de gewone suite slaat dit over. Draai het met
(opdracht en voorwaarden: `documentatie/beheer/lokaal-starten.md`, kopje Schermen voor de README):

    uv run env PYTHONPATH=.:tests pytest -p conftest -p e2e.conftest -p no:cacheprovider \
        tests/e2e/screenshots_readme.py

De klok staat vast op 1 december 2026 10:00 UTC (fixture `klok`) en de gegevens liggen op vaste datums,
dus elke run geeft dezelfde schermen. Alleen de lettertypen en de Postgres-versie van de machine kunnen
een pixel verschuiven. De database is de testdatabase (`TEST_DATABASE_URL`), nooit die van de dev-compose.
"""

from datetime import date, time, timedelta
from pathlib import Path

import pyotp
import pytest
from playwright.sync_api import expect

from app.domein import log, tokens
from app.models import Activiteit, Feestdag, Keuze, Taakrun, Vakantie, WekelijkseTocht, db
from tests.e2e.hulp import nodig_uit, stel_in
from tests.e2e.test_accounts_e2e import nodig_uit_in_scherm

UIT = Path(__file__).parents[2] / "documentatie" / "afbeeldingen"
BREED = {"width": 1280, "height": 900}
SMAL = {"width": 360, "height": 780}

# (naam, commissie, soort, status, van, tot, begin, eind); datums als (jaar, maand, dag).
ACTIVITEITEN = [
    ("Winterse oefenavond", "Opleidingen", "thema_avond", "idee", (2026, 12, 10), None, (20, 0), (22, 0)),
    ("Kerstdiner in het clubhuis", "Feestcommissie", "overig", "klaar", (2026, 12, 18), None, (18, 0), (22, 0)),
    ("Toertocht Biesbosch", "Toercommissie", "overig", "idee", (2026, 12, 27), None, (9, 0), (16, 0)),
    ("Nieuwjaarsborrel", "Feestcommissie", "overig", "op_de_site", (2027, 1, 9), None, (16, 0), (19, 0)),
    ("Techniektraining wildwater", "Opleidingen", "techniektraining", "idee", (2027, 1, 15), None, (19, 30), (21, 30)),
    ("Ledenvergadering", "Bestuur", "overig", "idee", (2027, 1, 23), None, (11, 0), (13, 0)),
    ("Open dag", "Opleidingen", "open_dag", "concept", (2027, 3, 13), None, (10, 0), (15, 0)),
    ("Schoonmaakdag clubhuis", "Beheer", "overig", "klaar", (2027, 3, 27), None, (9, 0), (13, 0)),
    ("Seizoensopening", "Feestcommissie", "overig", "concept", (2027, 4, 17), None, (14, 0), (17, 0)),
    ("Wildwatertocht Ardennen", "Toercommissie", "overig", "klaar", (2027, 5, 6), (2027, 5, 9), None, None),
    ("Zomerkamp", "Jeugd", "overig", "idee", (2027, 7, 12), (2027, 7, 16), None, None),
]  # fmt: skip
VAKANTIES = [
    ("Kerstvakantie", (2026, 12, 19), (2027, 1, 3)),
    ("Voorjaarsvakantie", (2027, 2, 20), (2027, 2, 28)),
    ("Meivakantie", (2027, 4, 24), (2027, 5, 9)),
    ("Zomervakantie", (2027, 7, 10), (2027, 8, 22)),
]
FEESTDAGEN = [
    ("eerste_kerstdag", "Eerste Kerstdag", (2026, 12, 25)),
    ("tweede_kerstdag", "Tweede Kerstdag", (2026, 12, 26)),
    ("nieuwjaarsdag", "Nieuwjaarsdag", (2027, 1, 1)),
    ("koningsdag", "Koningsdag", (2027, 4, 27)),
    ("hemelvaartsdag", "Hemelvaartsdag", (2027, 5, 6)),
]


def _dag(d):
    return date(*d)


def zaai(klok):
    """Vult de testdatabase met verzonnen planning; de aanroeper zit in de app-context."""
    for naam, van, tot in VAKANTIES:
        db.session.add(Vakantie(naam=naam, van=_dag(van), tot=_dag(tot)))
    for soort, naam, dag in FEESTDAGEN:
        db.session.add(Feestdag(jaar=dag[0], soort=soort, naam=naam, datum=_dag(dag)))
    db.session.add(
        WekelijkseTocht(
            naam="Woensdagavondtocht", weekdag=2, begin=time(19), eind=time(21), periode="zomertijd"
        )
    )
    for naam, commissie, soort, status, van, tot, begin, eind in ACTIVITEITEN:
        db.session.add(
            Activiteit(
                jaar=van[0], status=status, naam=naam, commissie=commissie, soort=soort,
                datum=_dag(van), einddatum=_dag(tot or van),
                begin=time(*begin) if begin else None, eind=time(*eind) if eind else None,
            )
        )  # fmt: skip
    for soort, wp_id, naam in (
        ("categorie", 31, "testcategorie"), ("categorie", 32, "opleidingen"), ("tag", 41, "testtag"),
        ("locatie", 11, "Testlocatie"), ("organisator", 21, "Testorganisator A"),
    ):  # fmt: skip
        db.session.add(Keuze(soort=soort, wp_id=wp_id, naam=naam))
    # Een gezonde worker en twee geslaagde lezingen, zodat /status geen waarschuwing toont.
    nu = klok.tijd
    db.session.add_all(
        [
            Taakrun(taak="hartslag", status="geslaagd", gestart_op=nu, bijgewerkt_op=nu),
            Taakrun(taak="opschoning", status="geslaagd", gestart_op=nu.replace(hour=4, minute=0)),
            Taakrun(
                taak="lezen_rijksoverheid", status="geslaagd", gestart_op=nu.replace(hour=4, minute=10),
                aantallen={"nieuw": 0, "bijgewerkt": 2, "overgeslagen": 40, "ongeldig": 0},
            ),
            Taakrun(
                taak="lezen_uitdordrecht", status="geslaagd", gestart_op=nu - timedelta(days=3),
                aantallen={"nieuw": 3, "bijgewerkt": 0, "overgeslagen": 12, "ongeldig": 0},
            ),
        ]
    )  # fmt: skip
    for naam, recht in (
        ("integratie-rijksoverheid", "vakanties:importeren"),
        ("integratie-uitdordrecht", "evenementen:importeren"),
    ):
        tokens.maak(naam, [recht], [], None, log.CLI, nu)
    db.session.commit()


@pytest.fixture
def totp_op_de_klok(klok, monkeypatch):
    """De authenticator toont de code van de vaste klok, zodat de TOTP-stap van `stel_in` klopt."""
    monkeypatch.setattr(pyotp.TOTP, "now", lambda self: self.at(klok.tijd))


@pytest.fixture
def vaste_status(klok, monkeypatch):
    """`/status` rekent met de vaste klok in plaats van de echte tijd."""
    from app import beheer

    echt = beheer.lees_status
    monkeypatch.setattr(beheer, "lees_status", lambda _nu: echt(klok.tijd))


def als_nieuw_account(klok, browser, link, naam, venster=BREED):
    """Stelt een account in, in een eigen browservenster; daarna staat de klok 30 seconden verder."""
    pagina = browser.new_context(viewport=venster, locale="nl-NL").new_page()
    stel_in(pagina, link, naam)
    klok.vooruit(seconds=30)
    return pagina


def foto(pagina, naam, **opties):
    UIT.mkdir(parents=True, exist_ok=True)
    pagina.screenshot(path=UIT / f"{naam}.png", animations="disabled", **opties)


def test_maak_de_schermen_voor_de_readme(live, page, browser, klok, totp_op_de_klok, vaste_status):
    app, basis = live
    with app.app_context():
        zaai(klok)
    page.set_viewport_size(BREED)
    stel_in(page, nodig_uit(app, "Bram"), "Bram")
    klok.vooruit(seconds=30)
    page.get_by_role("link", name="Accounts").click()
    wies = als_nieuw_account(klok, browser, nodig_uit_in_scherm(page, "Wies", "bewerker"), "Wies")
    kees = als_nieuw_account(klok, browser, nodig_uit_in_scherm(page, "Kees", "kijker"), "Kees")

    wies.goto(f"{basis}/kalender")
    expect(wies.get_by_role("heading", name="Kalender")).to_be_visible()
    foto(wies, "kalender", clip={"x": 0, "y": 0, "width": 1280, "height": 1100}, full_page=True)

    kees.goto(basis)
    expect(kees.get_by_role("heading", name="Ideeën in de komende 8 weken")).to_be_visible()
    foto(kees, "dashboard", full_page=True)

    with app.app_context():
        activiteit_id = db.session.scalar(
            db.select(Activiteit.id).where(Activiteit.naam == "Toertocht Biesbosch")
        )
    wies.goto(f"{basis}/activiteiten/{activiteit_id}")
    expect(wies.get_by_text("Waarschuwing W6")).to_be_visible()
    foto(
        wies,
        "activiteit-met-waarschuwing",
        clip={"x": 0, "y": 0, "width": 1280, "height": 1000},
        full_page=True,
    )

    page.goto(f"{basis}/status")
    expect(page.get_by_role("heading", name="Status")).to_be_visible()
    foto(page, "status", full_page=True)

    wies.set_viewport_size(SMAL)
    wies.goto(f"{basis}/kalender")
    expect(wies.get_by_role("heading", name="Kalender")).to_be_visible()
    # Vanaf de eerste maand, zodat het raster in beeld staat en niet alleen de uitleg erboven.
    maand = wies.get_by_role("heading", name="december 2026").bounding_box()
    foto(
        wies,
        "kalender-mobiel",
        clip={"x": 0, "y": maand["y"] - 16, "width": 360, "height": 780},
        full_page=True,
    )
