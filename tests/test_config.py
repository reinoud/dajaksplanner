"""config.py: ontbrekende en ongeldige waarden stoppen de start, met een melding zonder waarde."""

import pytest

from app import create_app
from app.config import ConfigFout, laad


def test_geldige_omgeving_geeft_instellingen(omgeving):
    instellingen = laad()
    assert instellingen["DIENST"] == "web"
    assert instellingen["BASIS_URL"] == "http://localhost:8080"
    assert instellingen["SESSION_COOKIE_SECURE"] is False


@pytest.mark.parametrize(
    "naam", ["DATABASE_URL", "BASIS_URL", "DOMEIN", "SECRET_KEY", "TOTP_SLEUTEL"]
)
def test_ontbrekende_verplichte_waarde_noemt_de_variabele(omgeving, naam):
    omgeving.delenv(naam)
    with pytest.raises(ConfigFout, match=naam):
        laad()


@pytest.mark.parametrize(
    ("naam", "waarde", "melding"),
    [
        ("SECRET_KEY", "te-kort-geheim", "SECRET_KEY"),
        ("TOTP_SLEUTEL", "geen-fernet-sleutel", "TOTP_SLEUTEL"),
        ("APP_OMGEVING", "acceptatie", "APP_OMGEVING"),
        ("DIENST", "bot", "DIENST"),
        ("LOG_NIVEAU", "luid", "LOG_NIVEAU"),
        ("DOMEIN", "anders.example", "DOMEIN"),
        ("PROXY_HOPS", "-1", "PROXY_HOPS"),
        ("PROXY_HOPS", "veel", "PROXY_HOPS"),
        ("KOPPELNET", "geen-netwerk", "KOPPELNET"),
        ("KOPPELNET", "10.207.0.5/24", "KOPPELNET"),
    ],
)
def test_ongeldige_waarde_noemt_de_variabele_maar_niet_de_waarde(omgeving, naam, waarde, melding):
    omgeving.setenv(naam, waarde)
    with pytest.raises(ConfigFout, match=melding) as fout:
        laad()
    assert waarde not in str(fout.value)


def test_productie_vraagt_https_en_certresolver(omgeving):
    omgeving.setenv("APP_OMGEVING", "productie")
    with pytest.raises(ConfigFout, match="https://"):
        laad()
    omgeving.setenv("BASIS_URL", "https://planner.example")
    omgeving.setenv("DOMEIN", "planner.example")
    with pytest.raises(ConfigFout, match="TRAEFIK_CERTRESOLVER"):
        laad()
    omgeving.setenv("TRAEFIK_CERTRESOLVER", "letsencrypt")
    assert laad()["SESSION_COOKIE_SECURE"] is True


def test_waarde_uit_bestand(omgeving, tmp_path):
    bestand = tmp_path / "secret"
    bestand.write_text("y" * 40 + "\n")
    omgeving.delenv("SECRET_KEY")
    omgeving.setenv("SECRET_KEY_FILE", str(bestand))
    assert laad()["SECRET_KEY"] == "y" * 40


def test_onleesbaar_bestand_noemt_de_variabele(omgeving, tmp_path):
    omgeving.setenv("SECRET_KEY_FILE", str(tmp_path / "bestaat-niet"))
    with pytest.raises(ConfigFout, match="SECRET_KEY_FILE"):
        laad()


def test_worker_heeft_alleen_de_database_nodig(omgeving):
    for naam in ("BASIS_URL", "DOMEIN", "SECRET_KEY", "TOTP_SLEUTEL"):
        omgeving.delenv(naam)
    omgeving.setenv("DIENST", "worker")
    instellingen = laad()
    assert instellingen["DIENST"] == "worker"
    assert "SECRET_KEY" not in instellingen


def test_create_app_stopt_met_een_regel_zonder_waarde(omgeving):
    omgeving.delenv("SECRET_KEY")
    with pytest.raises(SystemExit) as stop:
        create_app()
    assert "SECRET_KEY" in str(stop.value)


def test_worker_leest_opschoontijdstip_en_tijdzone(omgeving):
    omgeving.setenv("DIENST", "worker")
    omgeving.setenv("OPSCHOON_TIJDSTIP", "03:30")
    instellingen = laad()
    assert (instellingen["OPSCHOON_TIJDSTIP"].hour, instellingen["OPSCHOON_TIJDSTIP"].minute) == (
        3,
        30,
    )
    assert str(instellingen["TZ"]) == "Europe/Amsterdam"


@pytest.mark.parametrize(
    ("naam", "waarde"),
    [("OPSCHOON_TIJDSTIP", "25:00"), ("OPSCHOON_TIJDSTIP", "vier uur"), ("TZ", "Nergens/Niets")],
)
def test_worker_weigert_een_ongeldig_tijdstip_of_tijdzone(omgeving, naam, waarde):
    omgeving.setenv("DIENST", "worker")
    omgeving.setenv(naam, waarde)
    with pytest.raises(ConfigFout, match="OPSCHOON_TIJDSTIP") as fout:
        laad()
    assert waarde not in str(fout.value)


def test_conceptenschakelaar_staat_standaard_uit(omgeving):
    assert laad()["CONCEPTEN_INGESCHAKELD"] == "uit"


def test_conceptenschakelaar_accepteert_aan_en_weigert_de_rest(omgeving):
    omgeving.setenv("CONCEPTEN_INGESCHAKELD", "aan")
    assert laad()["CONCEPTEN_INGESCHAKELD"] == "aan"

    omgeving.setenv("CONCEPTEN_INGESCHAKELD", "misschien")
    with pytest.raises(ConfigFout, match="CONCEPTEN_INGESCHAKELD") as fout:
        laad()
    assert "misschien" not in str(fout.value)


# WEBAUTHN_RP_ID (ADR-001, ADR-009)


def test_de_rp_id_is_standaard_de_host_uit_basis_url(omgeving):
    assert laad()["WEBAUTHN_RP_ID"] == "localhost"


def test_een_lege_rp_id_geeft_de_host(omgeving):
    omgeving.setenv("WEBAUTHN_RP_ID", "")

    assert laad()["WEBAUTHN_RP_ID"] == "localhost"


def test_een_rp_id_mag_een_domein_boven_de_host_zijn(omgeving):
    omgeving.setenv("BASIS_URL", "https://planner.dajaks.example")
    omgeving.setenv("DOMEIN", "planner.dajaks.example")
    omgeving.setenv("WEBAUTHN_RP_ID", "dajaks.example")

    assert laad()["WEBAUTHN_RP_ID"] == "dajaks.example"


def test_een_losse_topdomeinnaam_als_rp_id_wordt_geweigerd(omgeving):
    omgeving.setenv("BASIS_URL", "https://planner.dajaks.example")
    omgeving.setenv("DOMEIN", "planner.dajaks.example")
    omgeving.setenv("WEBAUTHN_RP_ID", "example")

    with pytest.raises(ConfigFout, match="WEBAUTHN_RP_ID"):
        laad()


@pytest.mark.parametrize("rp_id", ["anders.example", "ocalhost", "localhost.example"])
def test_een_rp_id_die_niet_bij_de_host_hoort_noemt_de_variabele_maar_niet_de_waarde(
    omgeving, rp_id
):
    omgeving.setenv("WEBAUTHN_RP_ID", rp_id)

    with pytest.raises(ConfigFout, match="WEBAUTHN_RP_ID") as fout:
        laad()

    assert rp_id not in str(fout.value)


def test_koppelnet_is_standaard_het_subnet_van_adr_009(omgeving):
    assert str(laad()["KOPPELNET"]) == "10.207.0.0/24"


def test_koppelnet_uit_de_omgeving(omgeving):
    omgeving.setenv("KOPPELNET", "172.20.0.0/16")

    assert str(laad()["KOPPELNET"]) == "172.20.0.0/16"


@pytest.fixture
def api_omgeving(omgeving):
    """De omgeving van de container api: geen sleutels voor sessies of TOTP, wel het proxygeheim."""
    omgeving.setenv("DIENST", "api")
    omgeving.setenv("API_PROXY_GEHEIM", "g" * 32)
    for naam in ("SECRET_KEY", "TOTP_SLEUTEL", "BASIS_URL", "DOMEIN"):
        omgeving.delenv(naam)
    return omgeving


def test_api_start_met_alleen_database_en_proxygeheim(api_omgeving):
    instellingen = laad()
    assert instellingen["DIENST"] == "api"
    assert instellingen["API_PROXY_GEHEIM"] == "g" * 32
    assert instellingen["PROXY_HOPS"] == 1
    assert "SECRET_KEY" not in instellingen and "KOPPELNET" not in instellingen


@pytest.mark.parametrize("naam", ["DATABASE_URL", "API_PROXY_GEHEIM"])
def test_api_zonder_verplichte_waarde_noemt_de_variabele(api_omgeving, naam):
    api_omgeving.delenv(naam)
    with pytest.raises(ConfigFout, match=naam):
        laad()


@pytest.mark.parametrize(
    ("naam", "waarde"),
    [("API_PROXY_GEHEIM", "g" * 31), ("API_PROXY_GEHEIM", ""), ("PROXY_HOPS", "-1")],
)
def test_api_met_een_ongeldige_waarde_stopt_zonder_de_waarde_te_noemen(api_omgeving, naam, waarde):
    api_omgeving.setenv(naam, waarde)
    with pytest.raises(ConfigFout, match=naam) as fout:
        laad()
    assert "ggggg" not in str(fout.value)


def test_api_leest_het_proxygeheim_ook_uit_een_bestand(api_omgeving, tmp_path):
    bestand = tmp_path / "geheim"
    bestand.write_text("h" * 40 + "\n")
    api_omgeving.delenv("API_PROXY_GEHEIM")
    api_omgeving.setenv("API_PROXY_GEHEIM_FILE", str(bestand))
    assert laad()["API_PROXY_GEHEIM"] == "h" * 40


def test_web_en_worker_hebben_het_proxygeheim_niet_nodig(omgeving):
    omgeving.delenv("API_PROXY_GEHEIM", raising=False)
    assert laad()["DIENST"] == "web"
    omgeving.setenv("DIENST", "worker")
    assert "API_PROXY_GEHEIM" not in laad()
