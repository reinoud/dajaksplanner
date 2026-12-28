"""Accounts beheren en herstellen (M1-05, ADR-001, ADR-015), per acceptatiecriterium.

Namen en wachtwoorden zijn verzonnen. De klok staat vast; `klok.vooruit` schuift hem op. Een
account dat net is ingesteld heeft zijn TOTP-stap gebruikt: zet de klok minstens 30 seconden
vooruit voor de inlog.
"""

import re
import threading
from types import SimpleNamespace

import pyotp
import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.orm import Session

from app.domein import accounts, log
from app.models import Gebruiker, Logregel, Uitnodiging, db
from tests.hulp import csrf, log_in, post

LIJST = "/gebruikers"
LINK = re.compile(r"/uitnodiging/([\w-]+)")


def inloggen_als(web, maak_account, klok, naam, rol):
    """Maakt het account en logt in met een eigen client; geeft de client en het account."""
    account = maak_account(naam, rol)
    klok.vooruit(seconds=60)
    client = web.test_client()
    log_in(client, account, klok)
    return SimpleNamespace(client=client, account=account)


@pytest.fixture
def bram(web, maak_account, klok):
    """Bram, beheerder en ingelogd."""
    return inloggen_als(web, maak_account, klok, "Bram", "beheerder")


def doe(client, pad, formulier=None):
    """Een POST met CSRF-token van het accountscherm."""
    return post(client, pad, formulier or {}, LIJST)


def rij(web, naam):
    """De velden van een account, los van een sessie."""
    with web.app_context():
        a = db.session.scalar(select(Gebruiker).filter_by(naam=naam))
        if a is None:
            return None
        return SimpleNamespace(
            id=a.id,
            rol=a.rol,
            actief=a.actief,
            sessieversie=a.sessieversie,
            wachtwoord=a.wachtwoordhash,
            totp=a.totp_geheim,
            stap=a.laatste_totp_stap,
        )


def regels(web, actie):
    with web.app_context():
        vraag = select(Logregel).where(Logregel.actie == actie).order_by(Logregel.id)
        return [
            SimpleNamespace(actor=r.actor_naam, verwijzingen=r.verwijzingen, gegevens=r.gegevens)
            for r in db.session.scalars(vraag)
        ]


def code_uit(antwoord):
    return LINK.search(antwoord.text).group(1)


def maak_klaar(web, maak_account, klok, naam, rol):
    """Een volledig ingesteld account zonder inlog."""
    maak_account(naam, rol)
    return rij(web, naam)


# 1. Uitnodigen


def test_uitnodigen_toont_de_link_een_keer_en_logt_met_de_rol(web, bram):
    antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "bewerker"})

    assert antwoord.status_code == 200
    code = code_uit(antwoord)
    assert rij(web, "Wies").rol == "bewerker"
    with web.app_context():
        assert accounts.uitnodiging_gebruiker(code).naam == "Wies"
        db.session.rollback()
    assert code not in bram.client.get(LIJST).text  # de link staat nergens meer
    [regel] = regels(web, "gebruiker.uitgenodigd")[-1:]
    assert (regel.actor, regel.gegevens) == ("Bram", {"rol": "bewerker"})
    assert regel.verwijzingen == [f"gebruiker:{rij(web, 'Wies').id}"]


def test_het_uitnodigingsformulier_heeft_geen_voorkeur_voor_een_rol(bram):
    html = bram.client.get(LIJST).text
    formulier = html[html.index('id="uitnodig-rol"') :]
    formulier = formulier[: formulier.index("</select>")]

    assert "selected" in formulier.split("</option>")[0]  # alleen de lege keuze
    assert formulier.count("selected") == 1


@pytest.mark.parametrize(
    ("naam", "rol", "tekst"),
    [("Wies", "", "Kies een rol"), ("Wies", "admin", "Kies een rol"), ("W", "kijker", "naam is")],
)
def test_uitnodigen_zonder_geldige_rol_of_naam_wordt_geweigerd(web, bram, naam, rol, tekst):
    antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": naam, "rol": rol})

    assert antwoord.status_code == 422
    assert tekst in antwoord.text
    assert rij(web, naam) is None
    assert len(regels(web, "gebruiker.uitgenodigd")) == 1  # alleen die van Bram zelf


def test_uitnodigen_van_een_naam_met_methode_wijst_naar_herstellen(web, bram, maak_account):
    maak_account("Wies", "kijker")

    antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": "wies", "rol": "bewerker"})

    assert antwoord.status_code == 422
    assert "Gebruik Herstellen" in antwoord.text
    assert rij(web, "Wies").rol == "kijker"


def test_opnieuw_uitnodigen_met_een_andere_rol_wordt_geweigerd(web, bram):
    doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"})
    aantal = len(regels(web, "gebruiker.uitgenodigd"))

    antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "beheerder"})

    assert antwoord.status_code == 422
    assert "heeft al de rol kijker" in antwoord.text
    assert rij(web, "Wies").rol == "kijker"
    assert len(regels(web, "gebruiker.uitgenodigd")) == aantal  # geen logregel bij weigering
    assert regels(web, "gebruiker.rol_gewijzigd") == []


def test_opnieuw_uitnodigen_met_dezelfde_rol_geeft_een_nieuwe_link_en_logregel(web, bram):
    eerste = code_uit(doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"}))

    antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"})

    assert antwoord.status_code == 200
    assert code_uit(antwoord) != eerste
    assert [r.gegevens for r in regels(web, "gebruiker.uitgenodigd")][-2:] == [
        {"rol": "kijker"},
        {"rol": "kijker"},
    ]
    assert rij(web, "Wies").rol == "kijker"


# 2. Recente inlog


def acties_met_effect(web, maak_account, klok):
    """Per handeling: de POST, een controle dat hij is uitgevoerd en de logactie."""
    wies = maak_klaar(web, maak_account, klok, "Wies", "kijker")
    kees = maak_klaar(web, maak_account, klok, "Kees", "kijker")
    return {
        "uitnodigen": (
            "/gebruikers/uitnodigen",
            {"naam": "Joke", "rol": "kijker"},
            lambda: rij(web, "Joke") is not None,
            "gebruiker.uitgenodigd",
        ),
        "rol": (
            f"/gebruikers/{wies.id}/rol",
            {"rol": "bewerker"},
            lambda: rij(web, "Wies").rol == "bewerker",
            "gebruiker.rol_gewijzigd",
        ),
        "blokkeren": (
            f"/gebruikers/{wies.id}/blokkeren",
            {},
            lambda: not rij(web, "Wies").actief,
            "gebruiker.geblokkeerd",
        ),
        "verwijderen": (
            f"/gebruikers/{kees.id}/verwijderen",
            {},
            lambda: rij(web, "Kees") is None,
            "gebruiker.verwijderd",
        ),
        "herstellen": (
            f"/gebruikers/{wies.id}/herstellen",
            {},
            lambda: rij(web, "Wies").wachtwoord is None,
            "gebruiker.hersteld",
        ),
    }


@pytest.mark.parametrize("actie", ["uitnodigen", "rol", "blokkeren", "verwijderen", "herstellen"])
def test_na_tien_minuten_volgt_eerst_een_nieuwe_inlog_en_dan_gaat_de_handeling_door(
    web, bram, maak_account, klok, actie
):
    pad, formulier, gedaan, logactie = acties_met_effect(web, maak_account, klok)[actie]
    aantal = len(regels(web, logactie))
    klok.vooruit(minutes=11)

    antwoord = doe(bram.client, pad, formulier)

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/inloggen")
    assert not gedaan()  # nog niets gebeurd
    assert len(regels(web, logactie)) == aantal
    assert "ouder dan 10 minuten" in bram.client.get("/inloggen").text

    log_in(bram.client, bram.account, klok)
    hervat = bram.client.get("/gebruikers/hervat")
    assert hervat.status_code == 200
    assert not gedaan()  # de bevestiging voert niets uit

    uitkomst = post(bram.client, "/gebruikers/hervat", {}, "/gebruikers/hervat")
    assert uitkomst.status_code in (200, 302)
    assert gedaan()
    assert len(regels(web, logactie)) == aantal + 1


def test_binnen_tien_minuten_is_geen_nieuwe_inlog_nodig(web, bram, klok):
    klok.vooruit(minutes=9, seconds=59)

    antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"})

    assert antwoord.status_code == 200
    assert rij(web, "Wies") is not None


def test_een_andere_beheerder_erft_de_onthouden_handeling_niet(web, bram, maak_account, klok):
    kees = inloggen_als(web, maak_account, klok, "Kees", "beheerder")
    klok.vooruit(minutes=11)
    doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"})

    log_in(bram.client, kees.account, klok)  # Kees logt in op Brams browser
    antwoord = bram.client.get("/gebruikers/hervat")

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/gebruikers")
    assert rij(web, "Wies") is None


def test_hervatten_voor_een_intussen_verwijderd_account(web, bram, maak_account, klok):
    maak_account("Wies", "kijker")
    wies_id = rij(web, "Wies").id
    klok.vooruit(minutes=11)
    doe(bram.client, f"/gebruikers/{wies_id}/blokkeren")
    with web.app_context():  # een andere beheerder verwijdert Wies intussen
        db.session.delete(db.session.get(Gebruiker, wies_id))
        db.session.commit()
    log_in(bram.client, bram.account, klok)

    assert "een account dat niet meer bestaat" in bram.client.get("/gebruikers/hervat").text
    antwoord = post(bram.client, "/gebruikers/hervat", {}, "/gebruikers/hervat")

    assert antwoord.status_code == 422
    assert "bestaat niet meer" in antwoord.text
    assert regels(web, "gebruiker.geblokkeerd") == []


def test_de_bevestiging_noemt_de_rol(web, bram, klok):
    klok.vooruit(minutes=11)
    doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "bewerker"})
    log_in(bram.client, bram.account, klok)

    assert "met de rol <strong>bewerker</strong>" in bram.client.get("/gebruikers/hervat").text


def test_een_onthouden_handeling_vervalt_na_tien_minuten(web, bram, klok):
    klok.vooruit(minutes=11)
    doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"})
    log_in(bram.client, bram.account, klok)
    token = csrf(bram.client, "/gebruikers/hervat")  # de bevestiging staat open
    klok.vooruit(minutes=11)

    antwoord = bram.client.post("/gebruikers/hervat", data={"csrf_token": token})

    assert antwoord.status_code == 302
    assert rij(web, "Wies") is None


def test_hervat_zonder_onthouden_handeling_gaat_naar_het_scherm(bram):
    antwoord = bram.client.get("/gebruikers/hervat")

    assert antwoord.status_code == 302
    assert antwoord.headers["Location"].endswith("/gebruikers")


def test_terug_naar_het_scherm_laat_een_onthouden_handeling_los(web, bram, klok):
    klok.vooruit(minutes=11)
    doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"})

    assert bram.client.get(LIJST).status_code == 200
    assert bram.client.get("/gebruikers/hervat").status_code == 302
    assert "ouder dan 10 minuten" not in bram.client.get("/inloggen").text


def test_zonder_csrf_token_geeft_een_post_400(web, bram):
    assert bram.client.post("/gebruikers/uitnodigen", data={"naam": "Wies"}).status_code == 400


# 3. De laatste beheerder


@pytest.mark.parametrize(
    ("actie", "logactie"),
    [
        ("blokkeren", "gebruiker.geblokkeerd"),
        ("verwijderen", "gebruiker.verwijderd"),
        ("herstellen", "gebruiker.hersteld"),
    ],
)
def test_een_beheerder_doet_dit_niet_bij_zichzelf(web, bram, actie, logactie):
    ik = rij(web, "Bram")

    antwoord = doe(bram.client, f"/gebruikers/{ik.id}/{actie}")

    assert antwoord.status_code == 422
    assert "eigen account" in antwoord.text
    assert rij(web, "Bram").actief
    assert rij(web, "Bram").wachtwoord
    assert regels(web, logactie) == []  # geen logregel


def test_de_enige_beheerder_maakt_zichzelf_geen_bewerker(web, bram):
    antwoord = doe(bram.client, f"/gebruikers/{rij(web, 'Bram').id}/rol", {"rol": "bewerker"})

    assert antwoord.status_code == 422
    assert "minstens één actieve beheerder" in antwoord.text
    assert rij(web, "Bram").rol == "beheerder"
    assert regels(web, "gebruiker.rol_gewijzigd") == []


def test_een_beheerder_zonder_inlogmethode_telt_niet_mee(web, bram):
    doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Kees", "rol": "beheerder"})

    antwoord = doe(bram.client, f"/gebruikers/{rij(web, 'Bram').id}/rol", {"rol": "bewerker"})

    assert antwoord.status_code == 422
    assert rij(web, "Bram").rol == "beheerder"


def test_met_een_tweede_actieve_beheerder_mag_de_eerste_bewerker_worden(web, bram, maak_account):
    maak_account("Kees", "beheerder")

    antwoord = doe(bram.client, f"/gebruikers/{rij(web, 'Bram').id}/rol", {"rol": "bewerker"})

    assert antwoord.status_code == 302
    assert rij(web, "Bram").rol == "bewerker"
    # De rol komt uit de database: Bram heeft bij het volgende verzoek geen beheerrechten meer.
    assert bram.client.get(LIJST).status_code == 403


def test_een_geblokkeerde_beheerder_telt_niet_mee(web, bram, maak_account):
    maak_account("Kees", "beheerder")
    doe(bram.client, f"/gebruikers/{rij(web, 'Kees').id}/blokkeren")

    antwoord = doe(bram.client, f"/gebruikers/{rij(web, 'Bram').id}/rol", {"rol": "kijker"})

    assert antwoord.status_code == 422
    assert rij(web, "Bram").rol == "beheerder"


# 4. Racetest met twee echte verbindingen


def test_twee_beheerders_die_elkaar_tegelijk_bewerker_maken_laten_er_een_over(
    web, maak_account, monkeypatch
):
    """Thread A houdt het slot vast tot B erop wacht; zonder FOR UPDATE slaagt B meteen en blijft
    er geen beheerder over (dan faalt de eerste assert)."""
    maak_account("Bram", "beheerder")
    maak_account("Kees", "beheerder")
    bram, kees = rij(web, "Bram"), rij(web, "Kees")
    a_heeft_slot = threading.Event()
    a_mag_door = threading.Event()
    uitkomst = {}
    echt = log.schrijf

    def schrijf(actor, *args, **kwargs):
        if threading.current_thread().name == "A":
            a_heeft_slot.set()  # de rol van Kees is gewijzigd maar nog niet bevestigd
            assert a_mag_door.wait(timeout=10)
        return echt(actor, *args, **kwargs)

    monkeypatch.setattr(log, "schrijf", schrijf)

    def wijzig(naam, doel, actor):
        with web.app_context():  # een eigen verbinding
            try:
                accounts.rol_wijzigen(doel.id, "bewerker", log.Actor("account", actor.id, naam))
                uitkomst[naam] = "gelukt"
            except accounts.AccountFout as fout:
                uitkomst[naam] = str(fout)

    a = threading.Thread(target=wijzig, args=("A", kees, bram), name="A")
    b = threading.Thread(target=wijzig, args=("B", bram, kees), name="B")
    a.start()
    assert a_heeft_slot.wait(timeout=10)
    b.start()
    b.join(timeout=1)
    assert b.is_alive(), "B wacht op het slot van A"
    a_mag_door.set()
    a.join(timeout=10)
    b.join(timeout=10)

    assert uitkomst == {"A": "gelukt", "B": "Je bent geen actieve beheerder meer."}
    assert [rij(web, "Bram").rol, rij(web, "Kees").rol] == ["beheerder", "bewerker"]


# 5. Geblokkeerd


def test_een_geblokkeerd_account_verliest_zijn_lopende_sessie(web, bram, maak_account, klok):
    wies = inloggen_als(web, maak_account, klok, "Wies", "kijker")
    assert wies.client.get("/").status_code == 200
    voor = rij(web, "Wies")

    antwoord = doe(bram.client, f"/gebruikers/{voor.id}/blokkeren")

    assert antwoord.status_code == 302
    assert rij(web, "Wies").sessieversie == voor.sessieversie + 1
    verzoek = wies.client.get("/")
    assert verzoek.status_code == 302
    assert verzoek.headers["Location"].endswith("/inloggen")
    klok.vooruit(seconds=60)
    mislukt = log_in(wies.client, wies.account, klok)
    assert mislukt.status_code == 401
    assert "Inloggen is mislukt" in mislukt.text  # dezelfde melding als bij een foute code
    [regel] = regels(web, "gebruiker.geblokkeerd")
    assert (regel.actor, regel.verwijzingen) == ("Bram", [f"gebruiker:{voor.id}"])


def test_deblokkeren_laat_het_account_weer_inloggen(web, bram, maak_account, klok):
    wies = inloggen_als(web, maak_account, klok, "Wies", "kijker")
    wies_id = rij(web, "Wies").id
    doe(bram.client, f"/gebruikers/{wies_id}/blokkeren")
    klok.vooruit(seconds=60)

    doe(bram.client, f"/gebruikers/{wies_id}/deblokkeren")
    klok.vooruit(seconds=60)

    assert log_in(wies.client, wies.account, klok).status_code == 302
    assert len(regels(web, "gebruiker.gedeblokkeerd")) == 1


def test_blokkeren_laat_een_open_uitnodiging_vervallen(web, bram):
    code = code_uit(doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"}))

    doe(bram.client, f"/gebruikers/{rij(web, 'Wies').id}/blokkeren")

    with web.app_context(), pytest.raises(accounts.LinkOngeldig):
        accounts.uitnodiging_gebruiker(code)
    antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Wies", "rol": "kijker"})
    assert antwoord.status_code == 422
    assert "geblokkeerd" in antwoord.text


def test_dubbel_blokkeren_en_deblokkeren_van_een_actief_account_wordt_geweigerd(
    web, bram, maak_account
):
    maak_account("Wies", "kijker")
    wies_id = rij(web, "Wies").id

    assert doe(bram.client, f"/gebruikers/{wies_id}/deblokkeren").status_code == 422
    doe(bram.client, f"/gebruikers/{wies_id}/blokkeren")
    assert doe(bram.client, f"/gebruikers/{wies_id}/blokkeren").status_code == 422
    assert len(regels(web, "gebruiker.geblokkeerd")) == 1


# 6 en 7. Herstellen


def test_herstellen_trekt_alles_in_en_geeft_een_link_die_als_uitnodiging_werkt(
    web, bram, maak_account, klok
):
    wies = inloggen_als(web, maak_account, klok, "Wies", "bewerker")
    voor = rij(web, "Wies")
    assert voor.wachtwoord and voor.totp and voor.stap is not None

    antwoord = doe(bram.client, f"/gebruikers/{voor.id}/herstellen")

    assert antwoord.status_code == 200
    na = rij(web, "Wies")
    assert (na.wachtwoord, na.totp, na.stap) == (None, None, None)
    assert na.sessieversie == voor.sessieversie + 1
    assert na.rol == "bewerker"  # de rol blijft
    assert wies.client.get("/").status_code == 302  # lopende sessie weg
    klok.vooruit(seconds=60)
    assert log_in(wies.client, wies.account, klok).status_code == 401  # oud wachtwoord werkt niet

    code = code_uit(antwoord)
    nieuw = wies.client.get(f"/uitnodiging/{code}")
    assert nieuw.status_code == 200
    with web.app_context():
        geheim = accounts.totp_geheim_voor(code)
    klok.vooruit(seconds=60)
    ingesteld = post(
        wies.client,
        f"/uitnodiging/{code}",
        {
            "wachtwoord": "een-nieuw-wachtwoord",
            "herhaling": "een-nieuw-wachtwoord",
            "code": pyotp.TOTP(geheim).at(klok.tijd),
        },
    )
    assert ingesteld.status_code == 302
    assert wies.client.get("/").status_code == 200  # ingelogd met de nieuwe gegevens
    assert antwoord.text.count(code) == 1
    assert code not in bram.client.get(LIJST).text
    [regel] = regels(web, "gebruiker.hersteld")
    assert (regel.actor, regel.verwijzingen) == ("Bram", [f"gebruiker:{voor.id}"])


def test_een_nieuwe_herstellink_vervangt_de_vorige(web, bram, maak_account):
    maak_account("Wies", "kijker")
    wies_id = rij(web, "Wies").id

    eerste = code_uit(doe(bram.client, f"/gebruikers/{wies_id}/herstellen"))
    tweede = code_uit(doe(bram.client, f"/gebruikers/{wies_id}/herstellen"))

    with web.app_context():
        with pytest.raises(accounts.LinkOngeldig):
            accounts.uitnodiging_gebruiker(eerste)
        assert accounts.uitnodiging_gebruiker(tweede).naam == "Wies"


def test_herstellen_wist_ook_een_vergrendeling(web, bram, maak_account):
    maak_account("Wies", "kijker")
    with web.app_context():
        wies = db.session.scalar(select(Gebruiker).filter_by(naam="Wies"))
        wies.mislukte_pogingen = 3
        wies.geblokkeerd_tot = accounts.nu() + accounts.VERGRENDELTIJD
        db.session.commit()

    doe(bram.client, f"/gebruikers/{rij(web, 'Wies').id}/herstellen")

    with web.app_context():
        wies = db.session.scalar(select(Gebruiker).filter_by(naam="Wies"))
        assert (wies.mislukte_pogingen, wies.geblokkeerd_tot) == (0, None)


def test_een_geblokkeerd_account_herstel_je_pas_na_deblokkeren(web, bram, maak_account):
    maak_account("Wies", "kijker")
    wies_id = rij(web, "Wies").id
    doe(bram.client, f"/gebruikers/{wies_id}/blokkeren")

    antwoord = doe(bram.client, f"/gebruikers/{wies_id}/herstellen")

    assert antwoord.status_code == 422
    assert "Deblokkeer het eerst" in antwoord.text
    assert regels(web, "gebruiker.hersteld") == []


def test_de_cli_herstelt_ook_de_enige_beheerder(web, maak_account):
    maak_account("Bram", "beheerder")

    uitvoer = web.test_cli_runner().invoke(args=["gebruiker", "herstellen", " bram "])

    assert uitvoer.exit_code == 0, uitvoer.output
    code = LINK.search(uitvoer.output).group(1)
    assert rij(web, "Bram").wachtwoord is None
    with web.app_context():
        assert accounts.uitnodiging_gebruiker(code).naam == "Bram"
    [regel] = regels(web, "gebruiker.hersteld")
    assert regel.actor == "cli"


def test_de_cli_meldt_een_onbekend_of_geblokkeerd_account(web, bram, maak_account):
    maak_account("Wies", "kijker")
    doe(bram.client, f"/gebruikers/{rij(web, 'Wies').id}/blokkeren")

    onbekend = web.test_cli_runner().invoke(args=["gebruiker", "herstellen", "Joke"])
    geblokkeerd = web.test_cli_runner().invoke(args=["gebruiker", "herstellen", "Wies"])

    assert onbekend.exit_code != 0
    assert "bestaat niet" in onbekend.output
    assert geblokkeerd.exit_code != 0
    assert "Deblokkeer het eerst" in geblokkeerd.output
    assert regels(web, "gebruiker.hersteld") == []


# Verwijderen


def test_verwijderen_haalt_het_account_weg_en_de_naam_blijft_in_het_log(web, bram, maak_account):
    maak_account("Wies", "kijker")
    wies_id = rij(web, "Wies").id
    code = code_uit(doe(bram.client, f"/gebruikers/{wies_id}/herstellen"))  # een open uitnodiging

    antwoord = doe(bram.client, f"/gebruikers/{wies_id}/verwijderen")

    assert antwoord.status_code == 302
    assert rij(web, "Wies") is None
    with web.app_context():
        assert db.session.scalars(select(Uitnodiging)).all() == []
        with pytest.raises(accounts.LinkOngeldig):
            accounts.uitnodiging_gebruiker(code)
    [regel] = regels(web, "gebruiker.verwijderd")
    assert regel.gegevens == {"naam": "Wies", "rol": "kijker"}
    ingelogd = [r for r in regels(web, "gebruiker.ingelogd") if r.actor == "Wies"]
    assert ingelogd  # de eerdere logregels van Wies houden haar naam


def test_een_onbekend_account_geeft_een_melding_en_geen_logregel(web, bram):
    with web.app_context():
        aantal = db.session.scalar(select(func.count()).select_from(Logregel))
    for actie in ("blokkeren", "deblokkeren", "verwijderen", "herstellen"):
        antwoord = doe(bram.client, f"/gebruikers/9999/{actie}")
        assert antwoord.status_code == 422, actie
        assert "bestaat niet meer" in antwoord.text, actie
    with web.app_context():
        assert db.session.scalar(select(func.count()).select_from(Logregel)) == aantal


# Rol wijzigen


def test_rol_wijzigen_logt_oud_en_nieuw_en_geldt_zonder_nieuwe_inlog(web, bram, maak_account, klok):
    wies = inloggen_als(web, maak_account, klok, "Wies", "kijker")
    wies_id = rij(web, "Wies").id
    assert wies.client.get("/gebruikers").status_code == 403

    antwoord = doe(bram.client, f"/gebruikers/{wies_id}/rol", {"rol": "beheerder"})

    assert antwoord.status_code == 302
    assert wies.client.get("/gebruikers").status_code == 200  # zonder nieuwe inlog
    [regel] = regels(web, "gebruiker.rol_gewijzigd")
    assert (regel.actor, regel.gegevens) == ("Bram", {"rol": ["kijker", "beheerder"]})
    assert regel.verwijzingen == [f"gebruiker:{wies_id}"]


@pytest.mark.parametrize(
    ("rol", "tekst"), [("kijker", "heeft al deze rol"), ("admin", "Kies een rol")]
)
def test_rol_wijzigen_naar_dezelfde_of_een_onbekende_rol_wordt_geweigerd(
    web, bram, maak_account, rol, tekst
):
    maak_account("Wies", "kijker")

    antwoord = doe(bram.client, f"/gebruikers/{rij(web, 'Wies').id}/rol", {"rol": rol})

    assert antwoord.status_code == 422
    assert tekst in antwoord.text
    assert regels(web, "gebruiker.rol_gewijzigd") == []


# 8. Alleen voor de beheerder


@pytest.mark.parametrize("rol", ["bewerker", "kijker"])
def test_bewerker_en_kijker_krijgen_403_op_elke_accountroute(web, maak_account, klok, bram, rol):
    wies = inloggen_als(web, maak_account, klok, "Wies", rol)
    token = csrf(wies.client, "/")
    ik = rij(web, "Wies").id
    pad = {"X-CSRFToken": token}

    assert wies.client.get(LIJST).status_code == 403
    assert wies.client.get("/gebruikers/hervat").status_code == 403
    for adres in ("uitnodigen", f"{ik}/rol", f"{ik}/blokkeren", f"{ik}/deblokkeren"):
        antwoord = wies.client.post(f"/gebruikers/{adres}", headers=pad, data={"rol": "beheerder"})
        assert antwoord.status_code == 403, adres
    for adres in (f"{ik}/verwijderen", f"{ik}/herstellen"):
        assert wies.client.post(f"/gebruikers/{adres}", headers=pad).status_code == 403, adres
    assert rij(web, "Wies").rol == rol
    assert "Accounts" not in wies.client.get("/").text  # geen navigatielink


def test_zonder_inlog_gaat_een_accountroute_naar_inloggen(web):
    client = web.test_client()

    for pad in (LIJST, "/gebruikers/hervat"):
        assert client.get(pad).headers["Location"].endswith("/inloggen")


def test_de_beheerder_ziet_de_navigatielink_en_een_ingestelde_status(web, bram, maak_account):
    doe(bram.client, "/gebruikers/uitnodigen", {"naam": "Kees", "rol": "kijker"})

    html = bram.client.get("/").text
    assert f'href="{LIJST}"' in html

    lijst = bram.client.get(LIJST).text
    assert "Wacht op instellen" in lijst
    assert "Actief" in lijst
    assert "(jij)" in lijst


# Vangnet: het model en de rechten


def test_een_nieuw_account_is_standaard_actief(db_sessie):
    db_sessie.add(Gebruiker(naam="Bram", rol="beheerder"))
    db_sessie.commit()

    assert db_sessie.scalar(select(Gebruiker.actief)) is True


# Kleine herstellen (#58, #38, #61, #62)


@pytest.mark.parametrize(
    ("gid", "tekst"),
    [
        (2**31 - 1, "een account dat niet meer bestaat"),
        (2**31, "een account dat niet meer bestaat"),
        (2**64, "een account dat niet meer bestaat"),
    ],
)
def test_hervatten_met_een_te_groot_id_geeft_geen_500(web, bram, klok, gid, tekst):
    klok.vooruit(minutes=11)
    doe(bram.client, f"/gebruikers/{gid}/blokkeren")  # onthoudt de handeling met dit id
    log_in(bram.client, bram.account, klok)

    antwoord = bram.client.get("/gebruikers/hervat")

    assert antwoord.status_code == 200
    assert tekst in antwoord.text


def test_een_botsing_op_de_unieke_naam_bij_de_flush_geeft_een_melding(web, bram):
    """Een andere verbinding legt dezelfde naam vast net voor de INSERT van het nieuwe account."""

    def andere_beheerder(_sessie, _context, _instanties):
        with db.engine.begin() as verbinding:
            verbinding.execute(text("INSERT INTO gebruiker (naam, rol) VALUES ('Wies', 'kijker')"))

    event.listen(Session, "before_flush", andere_beheerder, once=True)
    try:
        antwoord = doe(bram.client, "/gebruikers/uitnodigen", {"naam": "wies", "rol": "kijker"})
    finally:  # once=True haalt hem pas weg als hij vuurt
        if event.contains(Session, "before_flush", andere_beheerder):
            event.remove(Session, "before_flush", andere_beheerder)

    assert antwoord.status_code == 422
    assert "Deze naam bestaat al." in antwoord.text
    assert len(regels(web, "gebruiker.uitgenodigd")) == 1  # alleen die van Bram zelf


def status_van(html, naam):
    """De status in de rij van dit account op het scherm Accounts."""
    return re.search(
        rf'<th scope="row">{naam}\b.*?</th>\s*<td>[^<]*</td>\s*<td>([^<]*)</td>', html, re.DOTALL
    ).group(1)


def _vergrendel_wies(web, maak_account, klok):
    maak_account("Wies", "kijker")
    with web.app_context():
        wies = db.session.scalar(select(Gebruiker).filter_by(naam="Wies"))
        wies.geblokkeerd_tot = klok.tijd + accounts.VERGRENDELTIJD
        db.session.commit()


def test_een_vergrendeling_staat_als_vergrendeld_op_het_scherm_en_verloopt(
    web, bram, maak_account, klok
):
    _vergrendel_wies(web, maak_account, klok)

    assert status_van(bram.client.get(LIJST).text, "Wies") == "Vergrendeld"
    klok.vooruit(seconds=accounts.VERGRENDELTIJD.total_seconds() - 1)
    assert status_van(bram.client.get(LIJST).text, "Wies") == "Vergrendeld"
    klok.vooruit(seconds=1)
    assert status_van(bram.client.get(LIJST).text, "Wies") == "Actief"


def test_de_uitleg_over_de_vergrendeling_staat_er_alleen_bij_een_vergrendeld_account(
    web, bram, maak_account, klok
):
    assert "Herstellen heft de vergrendeling op" not in bram.client.get(LIJST).text
    _vergrendel_wies(web, maak_account, klok)
    assert "Herstellen heft de vergrendeling op" in bram.client.get(LIJST).text
    klok.vooruit(seconds=accounts.VERGRENDELTIJD.total_seconds())
    assert "Herstellen heft de vergrendeling op" not in bram.client.get(LIJST).text


def test_herstellen_heft_de_vergrendeling_op_het_scherm_op(web, bram, maak_account, klok):
    _vergrendel_wies(web, maak_account, klok)

    doe(bram.client, f"/gebruikers/{rij(web, 'Wies').id}/herstellen")

    assert "Vergrendeld" not in bram.client.get(LIJST).text


def test_een_geblokkeerd_en_vergrendeld_account_toont_geblokkeerd(web, bram, maak_account, klok):
    _vergrendel_wies(web, maak_account, klok)
    doe(bram.client, f"/gebruikers/{rij(web, 'Wies').id}/blokkeren")

    lijst = bram.client.get(LIJST).text

    assert "Geblokkeerd" in lijst
    assert "Vergrendeld" not in lijst


def test_een_melding_voor_een_ingelogde_gebruiker_linkt_naar_de_startpagina(
    web, maak_account, klok
):
    wies = inloggen_als(web, maak_account, klok, "Wies", "kijker")

    antwoord = wies.client.get(LIJST)  # 403

    assert antwoord.status_code == 403
    assert 'href="/">Naar de startpagina' in antwoord.text
    assert "Naar inloggen" not in antwoord.text


def test_een_melding_voor_een_bezoeker_linkt_naar_inloggen(web):
    antwoord = web.test_client().post("/inloggen", data={})  # geen CSRF-token: 400

    assert antwoord.status_code == 400
    assert "Naar inloggen" in antwoord.text
    assert "Naar de startpagina" not in antwoord.text
