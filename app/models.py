"""De gedeelde databaseverbinding en de tabellen. Modellen komen met de stories die ze nodig hebben."""

from datetime import date, datetime, time

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, CIDR, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

db = SQLAlchemy()

Tijdstip = DateTime(timezone=True)


class Logregel(db.Model):
    """Alleen toevoegen: de rol van web heeft geen UPDATE of DELETE (ADR-006)."""

    __tablename__ = "logregel"
    __table_args__ = (
        CheckConstraint("actor_soort IN ('account', 'token', 'taak', 'cli')", name="actor_soort"),
        CheckConstraint("actor_rol IN ('beheerder', 'bewerker', 'kijker')", name="actor_rol"),
        Index("ix_logregel_tijdstip", "tijdstip"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    tijdstip: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())
    actor_soort: Mapped[str] = mapped_column(String(10))
    actor_id: Mapped[int | None]
    actor_naam: Mapped[str] = mapped_column(String(100))
    actor_rol: Mapped[str | None] = mapped_column(
        String(10)
    )  # de rol van een account bij het schrijven
    actie: Mapped[str] = mapped_column(String(50))
    verwijzingen: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    gegevens: Mapped[dict] = mapped_column(JSONB, server_default="{}")


class Taakrun(db.Model):
    """Eén run van een achtergrondtaak (ADR-007): wanneer, hoe het afliep en de aantallen."""

    __tablename__ = "taakrun"
    __table_args__ = (
        CheckConstraint("status IN ('bezig', 'geslaagd', 'mislukt')", name="status"),
        Index("ix_taakrun_gestart_op", "gestart_op"),
        Index(
            "uq_taakrun_hartslag", "taak", unique=True, postgresql_where=text("taak = 'hartslag'")
        ),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    taak: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(10))
    gestart_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())
    beeindigd_op: Mapped[datetime | None] = mapped_column(Tijdstip)
    aantallen: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    # Alleen een vaste omschrijving, nooit de tekst van een uitzondering (ADR-010).
    foutmelding: Mapped[str | None] = mapped_column(String(200))
    # Alleen de rij met taak 'hartslag': de worker werkt hem elke ronde bij.
    bijgewerkt_op: Mapped[datetime | None] = mapped_column(Tijdstip)


class GebruikteChallenge(db.Model):
    """Een WebAuthn-challenge die al is gebruikt (ADR-001); de opschoning verwijdert hem na 5 minuten."""

    __tablename__ = "gebruikte_challenge"
    __table_args__ = (Index("ix_gebruikte_challenge_gebruikt_op", "gebruikt_op"),)

    challenge: Mapped[bytes] = mapped_column(LargeBinary(32), primary_key=True)
    gebruikt_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())


class Gebruiker(db.Model):
    """Een account (ADR-001, ADR-015). Wachtwoordhash en TOTP-geheim zijn leeg tot de uitnodiging
    is gebruikt. De rol staat hier en nooit in de sessiecookie."""

    __tablename__ = "gebruiker"
    __table_args__ = (
        CheckConstraint("rol IN ('beheerder', 'bewerker', 'kijker')", name="rol"),
        # Eén account per naam, ongeacht hoofdletters: inloggen zoekt zonder onderscheid.
        Index("ux_gebruiker_naam", func.lower(db.literal_column("naam")), unique=True),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    naam: Mapped[str] = mapped_column(String(100))
    rol: Mapped[str] = mapped_column(String(10))
    wachtwoordhash: Mapped[str | None] = mapped_column(String(200))
    totp_geheim: Mapped[bytes | None] = mapped_column(LargeBinary)  # Fernet-token
    laatste_totp_stap: Mapped[int | None] = mapped_column(BigInteger)
    mislukte_pogingen: Mapped[int] = mapped_column(server_default="0")
    geblokkeerd_tot: Mapped[datetime | None] = mapped_column(Tijdstip)
    # Hoger zetten beëindigt alle sessies van het account (ADR-001).
    sessieversie: Mapped[int] = mapped_column(server_default="0")
    # Een geblokkeerd account (False) kan niet inloggen en zijn sessies eindigen.
    actief: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    # De passkeys gaan mee met het account: de database verwijdert ze (ON DELETE CASCADE).
    passkeys: Mapped[list[Passkey]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="Passkey.id"
    )


class Passkey(db.Model):
    """Een passkey van een account (ADR-001). Alleen voor de inlog; verdwijnt met het account."""

    __tablename__ = "passkey"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    gebruiker_id: Mapped[int] = mapped_column(
        ForeignKey("gebruiker.id", ondelete="CASCADE"), index=True
    )
    credential_id: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    publieke_sleutel: Mapped[bytes] = mapped_column(LargeBinary)
    teller: Mapped[int] = mapped_column(BigInteger)
    naam: Mapped[str] = mapped_column(String(100))
    aangemaakt_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())
    laatst_gebruikt_op: Mapped[datetime | None] = mapped_column(Tijdstip)


class Uitnodiging(db.Model):
    """De lopende uitnodiging van een account: één rij, een nieuwe vervangt de oude hash.
    Gebruik verwijdert de rij. De link zelf wordt niet bewaard, alleen de hash."""

    __tablename__ = "uitnodiging"

    gebruiker_id: Mapped[int] = mapped_column(
        ForeignKey("gebruiker.id", ondelete="CASCADE"), primary_key=True
    )
    code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    verloopt_op: Mapped[datetime] = mapped_column(Tijdstip)


class Vakantie(db.Model):
    """Een schoolvakantie (ADR-016, ADR-017). `herkomst` bepaalt wat de import ermee mag."""

    __tablename__ = "vakantie"
    __table_args__ = (
        CheckConstraint("van <= tot", name="periode"),
        CheckConstraint(
            "herkomst IN ('hand', 'import', 'aangepast', 'verwijderd')", name="herkomst"
        ),
        CheckConstraint("(herkomst = 'hand') = (bron_sleutel IS NULL)", name="sleutel"),
        Index("ix_vakantie_tot", "tot"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    naam: Mapped[str] = mapped_column(String(100))
    van: Mapped[date] = mapped_column(Date)
    tot: Mapped[date] = mapped_column(Date)  # inclusief
    herkomst: Mapped[str] = mapped_column(String(10), server_default="hand")
    bron_sleutel: Mapped[str | None] = mapped_column(String(200), unique=True)


class Evenement(db.Model):
    """Een evenement in de stad dat een waarschuwing kan geven (ADR-016, ADR-017)."""

    __tablename__ = "evenement"
    __table_args__ = (
        CheckConstraint("van <= tot", name="periode"),
        CheckConstraint(
            "herkomst IN ('hand', 'import', 'aangepast', 'verwijderd')", name="herkomst"
        ),
        CheckConstraint("(herkomst = 'hand') = (bron_sleutel IS NULL)", name="sleutel"),
        Index("ix_evenement_tot", "tot"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    naam: Mapped[str] = mapped_column(String(100))
    van: Mapped[date] = mapped_column(Date)
    tot: Mapped[date] = mapped_column(Date)  # inclusief
    zeker: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))  # anders geschat
    herkomst: Mapped[str] = mapped_column(String(10), server_default="hand")
    bron_sleutel: Mapped[str | None] = mapped_column(String(200), unique=True)


class Feestdag(db.Model):
    """Een feestdag in een jaar. De worker voegt alleen ontbrekende (jaar, soort) toe en wijzigt niets
    (ADR-007, ADR-016)."""

    __tablename__ = "feestdag"
    __table_args__ = (
        UniqueConstraint("jaar", "soort", name="uq_feestdag_jaar_soort"),
        CheckConstraint("herkomst IN ('berekend', 'aangepast', 'verwijderd')", name="herkomst"),
        Index("ix_feestdag_datum", "datum"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    jaar: Mapped[int]
    soort: Mapped[str] = mapped_column(String(50))  # de naam in kleine letters, zoals `koningsdag`
    naam: Mapped[str] = mapped_column(String(100))
    datum: Mapped[date] = mapped_column(Date)
    herkomst: Mapped[str] = mapped_column(String(10), server_default="berekend")


class WekelijkseTocht(db.Model):
    """Een vaste tocht op een weekdag, als achtergrondregel in de kalender (ADR-016)."""

    __tablename__ = "wekelijkse_tocht"
    __table_args__ = (
        CheckConstraint("weekdag BETWEEN 0 AND 6", name="weekdag"),
        CheckConstraint("begin < eind", name="tijden"),
        CheckConstraint("periode IN ('hele_jaar', 'zomertijd')", name="periode"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    naam: Mapped[str] = mapped_column(String(100))
    weekdag: Mapped[int] = mapped_column(SmallInteger)  # 0 maandag tot en met 6 zondag
    begin: Mapped[time] = mapped_column(Time)
    eind: Mapped[time] = mapped_column(Time)
    periode: Mapped[str] = mapped_column(String(10))


class VasteActiviteit(db.Model):
    """Een activiteit die elk jaar terugkomt; de planner stelt haar als idee voor (ADR-016).

    De parameters horen bij de vorm: `maanddag` maand, weekdag en n; `reeks` die drie plus aantal en
    stap (in weken); `relatief` precies één basis (basis_id of basis_wissel, het begin van de zomertijd of wintertijd), verschil (dagen, ook negatief) en een weekdag die mag
    ontbreken; `datum` heeft de datums in `vaste_activiteit_datum`. Geen persoonsgegevens (ADR-006).
    """

    __tablename__ = "vaste_activiteit"
    __table_args__ = (
        CheckConstraint(
            "soort IN ('open_dag', 'cursus_beginners', 'cursus_gevorderden', 'training', "
            "'techniektraining', 'thema_avond', 'overig')",
            name="soort",
        ),
        CheckConstraint("vorm IN ('maanddag', 'relatief', 'reeks', 'datum')", name="vorm"),
        CheckConstraint("dagen >= 1", name="dagen"),
        CheckConstraint("(begin IS NULL) = (eind IS NULL)", name="tijden"),
        CheckConstraint("variant IS NULL OR variant IN ('zaterdag', 'woensdag')", name="variant"),
        CheckConstraint("maand BETWEEN 1 AND 12", name="maand"),
        CheckConstraint("weekdag BETWEEN 0 AND 6", name="weekdag"),
        CheckConstraint("n IN (1, 2, 3, 4, -1)", name="n"),
        CheckConstraint("aantal >= 1 AND stap >= 1", name="reeks"),
        CheckConstraint("basis_id IS NULL OR basis_id <> id", name="basis"),
        # De worker rekent elke rij; een rij zonder haar parameters zou de hele taak laten mislukken.
        CheckConstraint(
            "CASE vorm WHEN 'maanddag' THEN maand IS NOT NULL AND weekdag IS NOT NULL "
            "AND n IS NOT NULL WHEN 'reeks' THEN maand IS NOT NULL AND weekdag IS NOT NULL "
            "AND n IS NOT NULL AND aantal IS NOT NULL AND stap IS NOT NULL "
            "WHEN 'relatief' THEN (basis_id IS NULL) <> (basis_wissel IS NULL) "
            "AND verschil IS NOT NULL ELSE true END",
            name="parameters",
        ),
        CheckConstraint("basis_wissel IN ('zomertijd', 'wintertijd')", name="basis_wissel"),
        CheckConstraint(
            "soort NOT IN ('cursus_beginners', 'cursus_gevorderden', 'training') "
            "OR variant IS NOT NULL",
            name="les_variant",
        ),
        CheckConstraint("niveau BETWEEN 0 AND 3", name="niveau"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    naam: Mapped[str] = mapped_column(String(100))
    commissie: Mapped[str] = mapped_column(String(100))
    soort: Mapped[str] = mapped_column(String(30))
    vorm: Mapped[str] = mapped_column(String(10))
    dagen: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    begin: Mapped[time | None] = mapped_column(Time)  # beide leeg is een hele dag
    eind: Mapped[time | None] = mapped_column(Time)
    beschrijving: Mapped[str] = mapped_column(String(2000), server_default="")
    niveau: Mapped[int] = mapped_column(
        SmallInteger, server_default="0"
    )  # kano-tekens, 0 tot en met 3
    overslaan: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    variant: Mapped[str | None] = mapped_column(String(10))
    maand: Mapped[int | None] = mapped_column(SmallInteger)
    weekdag: Mapped[int | None] = mapped_column(SmallInteger)
    n: Mapped[int | None] = mapped_column(SmallInteger)
    aantal: Mapped[int | None] = mapped_column(SmallInteger)
    stap: Mapped[int | None] = mapped_column(SmallInteger)
    basis_id: Mapped[int | None] = mapped_column(
        ForeignKey("vaste_activiteit.id", ondelete="RESTRICT")
    )
    basis_wissel: Mapped[str | None] = mapped_column(String(10))  # zomertijd of wintertijd
    verschil: Mapped[int | None] = mapped_column(SmallInteger)
    # Standaardkeuzes voor WordPress (M4-04, ADR-016): `wp_id` uit de keuzelijsten, zonder verwijzende sleutel.
    categorieen: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), server_default="{}")
    tags: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), server_default="{}")
    locatie: Mapped[int | None] = mapped_column(BigInteger)
    organisator: Mapped[int | None] = mapped_column(BigInteger)


class VasteActiviteitDatum(db.Model):
    """De datum van een vaste activiteit met de vorm `datum`, hooguit één per jaar."""

    __tablename__ = "vaste_activiteit_datum"
    __table_args__ = (
        UniqueConstraint("vaste_activiteit_id", "jaar", name="uq_vaste_activiteit_datum_jaar"),
        CheckConstraint("jaar = EXTRACT(YEAR FROM datum)", name="jaar"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    vaste_activiteit_id: Mapped[int] = mapped_column(
        ForeignKey("vaste_activiteit.id", ondelete="CASCADE")
    )
    jaar: Mapped[int] = mapped_column(SmallInteger)
    datum: Mapped[date] = mapped_column(Date)


class Activiteit(db.Model):
    """Een activiteit in de kalender; de taak `ideeen` maakt er als status `idee` (ADR-016).

    `vaste_activiteit_id` wordt leeg als de vaste activiteit verdwijnt. `jaar` is het jaar van de regel
    en `volgnummer` de plaats in de reeks; samen met de vaste activiteit zijn ze uniek, zodat een idee
    nooit dubbel komt; bij een idee van een vaste activiteit blijft `jaar` dus staan als een bewerker de
    datum wijzigt. `eigen_datum` zet M2-08 bij elke wijziging met de hand aan zo'n idee, ook als de datum
    gelijk blijft: de taak `ideeen` laat het idee dan staan.
    """

    __tablename__ = "activiteit"
    __table_args__ = (
        UniqueConstraint("vaste_activiteit_id", "jaar", "volgnummer", name="uq_activiteit_sleutel"),
        CheckConstraint("status IN ('idee', 'klaar', 'concept', 'op_de_site')", name="status"),
        CheckConstraint("einddatum >= datum", name="periode"),
        CheckConstraint("volgnummer >= 1", name="volgnummer"),
        CheckConstraint("niveau BETWEEN 0 AND 3", name="niveau"),
        CheckConstraint("(begin IS NULL) = (eind IS NULL)", name="tijden"),
        CheckConstraint(
            "niet_dit_jaar_op IS NOT NULL OR "
            "(niet_dit_jaar_door IS NULL AND niet_dit_jaar_reden IS NULL)",
            name="niet_dit_jaar",
        ),
        Index("ix_activiteit_datum", "datum"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    vaste_activiteit_id: Mapped[int | None] = mapped_column(
        ForeignKey("vaste_activiteit.id", ondelete="SET NULL")
    )
    jaar: Mapped[int] = mapped_column(SmallInteger)
    volgnummer: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    status: Mapped[str] = mapped_column(String(10), server_default="idee")
    naam: Mapped[str] = mapped_column(String(100))
    commissie: Mapped[str] = mapped_column(String(100))
    soort: Mapped[str] = mapped_column(String(30))
    datum: Mapped[date] = mapped_column(Date)
    einddatum: Mapped[date] = mapped_column(Date)  # inclusief; gelijk aan datum bij één dag
    begin: Mapped[time | None] = mapped_column(Time)
    eind: Mapped[time | None] = mapped_column(Time)
    variant: Mapped[str | None] = mapped_column(String(10))
    beschrijving: Mapped[str] = mapped_column(String(2000), server_default="")
    niveau: Mapped[int] = mapped_column(
        SmallInteger, server_default="0"
    )  # kano-tekens, 0 tot en met 3
    eigen_datum: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    # Dit jaar niet (M3-07): een gevuld tijdstip haalt het idee uit de kalender. Wie en reden gaan na
    # 5 jaar weg (ADR-006); het account kan eerder verdwijnen (ON DELETE SET NULL).
    niet_dit_jaar_op: Mapped[datetime | None] = mapped_column(Tijdstip)
    niet_dit_jaar_door: Mapped[int | None] = mapped_column(
        ForeignKey("gebruiker.id", ondelete="SET NULL")
    )
    niet_dit_jaar_reden: Mapped[str | None] = mapped_column(String(200))
    # Van de site (M4-02, ADR-012): `wp_id` is het id van het evenement; `van_site_weg_op` krijgt de datum
    # waarop een eerder gelezen activiteit niet meer op de site stond; `wekelijks` is een wekelijkse tocht
    # (alleen de categorie clubtochten), die kalender, dashboard en waarschuwingen overslaan.
    wp_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    van_site_weg_op: Mapped[date | None] = mapped_column(Date)
    wekelijks: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    # De keuzes voor WordPress (M4-04, ADR-012): `wp_id` uit de keuzelijsten, zonder verwijzende sleutel; een
    # `wp_id` die niet meer in de lijst staat, blijft staan. De organisator is uitgesteld (`deferred`): `planner_taken`
    # mag hem niet lezen (#48, migratie 0019), en dus laadt niets hem tenzij de code erom vraagt.
    categorieen: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), server_default="{}")
    tags: Mapped[list[int]] = mapped_column(ARRAY(BigInteger), server_default="{}")
    locatie: Mapped[int | None] = mapped_column(BigInteger)
    organisator: Mapped[int | None] = mapped_column(BigInteger, deferred=True)
    # Sinds wanneer de activiteit op concept staat (M4-08, ADR-010); leeg bij een andere status. Alleen web schrijft
    # hem (migratie 0021) en alleen de statuspagina leest hem, dus hij is uitgesteld.
    concept_sinds: Mapped[datetime | None] = mapped_column(Tijdstip, deferred=True)


class Keuze(db.Model):
    """Een keuze uit een van de vier keuzelijsten van de site (ADR-012). Elke lezing vervangt alle lijsten."""

    __tablename__ = "keuze"
    __table_args__ = (
        CheckConstraint("soort IN ('categorie', 'tag', 'locatie', 'organisator')", name="soort"),
    )

    soort: Mapped[str] = mapped_column(String(12), primary_key=True)
    wp_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    naam: Mapped[str] = mapped_column(String(100))


class Leesverzoek(db.Model):
    """De aanvraag van een beheerder voor een lezing van de site; `GET /site/leesverzoek` haalt hem op en
    verwijdert hem (ADR-012)."""

    __tablename__ = "leesverzoek"

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    aangevraagd_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())


class Opdracht(db.Model):
    """De opdracht om één activiteit, of bij een cursus of training één les, als concept in WordPress te zetten
    (ADR-012). `les` is 0 bij een activiteit zonder lessen. De rij bewaart de datum en tijden van de les; de rest
    van het concept komt uit `activiteit`. Open zolang `uitkomst` leeg is. Geen persoonsgegevens; web maakt de
    rij met de kolommen van migratie 0020 (nooit met de ORM: die zet ongezette kolommen op NULL)."""

    __tablename__ = "opdracht"
    __table_args__ = (
        UniqueConstraint("activiteit_id", "les", name="uq_opdracht_activiteit_les"),
        CheckConstraint("les BETWEEN 0 AND 4", name="les"),
        CheckConstraint("kenmerk ~ '^[0-9a-f]{16}$'", name="kenmerk"),
        CheckConstraint("einddatum >= datum", name="periode"),
        CheckConstraint("(begin IS NULL) = (eind IS NULL)", name="tijden"),
        CheckConstraint("uitkomst IN ('gelukt', 'mislukt', 'onzeker')", name="uitkomst"),
        CheckConstraint(
            "reden IN ('site_onbereikbaar', 'site_geweigerd', 'site_onleesbaar')", name="reden"
        ),
        CheckConstraint(
            "CASE WHEN uitkomst IN ('mislukt', 'onzeker') THEN reden IS NOT NULL "
            "ELSE reden IS NULL END",
            name="uitkomst_reden",
        ),
        CheckConstraint("uitkomst IS DISTINCT FROM 'gelukt' OR wp_id IS NOT NULL", name="gelukt"),
        CheckConstraint("NOT gepubliceerd OR wp_id IS NOT NULL", name="gepubliceerd"),
        CheckConstraint("wp_id >= 1", name="wp_id"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    activiteit_id: Mapped[int] = mapped_column(ForeignKey("activiteit.id", ondelete="RESTRICT"))
    les: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    kenmerk: Mapped[str] = mapped_column(String(16), unique=True)  # slug `planner-<kenmerk>`
    datum: Mapped[date] = mapped_column(Date)
    einddatum: Mapped[date] = mapped_column(Date)  # inclusief
    begin: Mapped[time | None] = mapped_column(Time)  # beide leeg is een hele dag
    eind: Mapped[time | None] = mapped_column(Time)
    uitkomst: Mapped[str | None] = mapped_column(String(10))  # leeg is open
    reden: Mapped[str | None] = mapped_column(String(20))
    wp_id: Mapped[int | None] = mapped_column(BigInteger, unique=True)
    gepubliceerd: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    aangemaakt_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())
    # Sinds wanneer de opdracht open is (M4-08): bij aanmaken, opnieuw openen en opnieuw klaarzetten.
    geopend_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())


class Robottoken(db.Model):
    """Een token voor een integratiecontainer (ADR-005). De waarde staat nergens: alleen de prefix en
    de SHA-256 van het hele token. Naam, rechten en whitelist veranderen niet; alleen `ingetrokken_op`
    (web) en `laatst_gebruikt_op` (de API, M3-02) worden bijgewerkt."""

    __tablename__ = "robottoken"
    __table_args__ = (
        CheckConstraint(
            "cardinality(rechten) >= 1 AND cardinality(whitelist) >= 1", name="niet_leeg"
        ),
        CheckConstraint("verloopt_op > aangemaakt_op", name="geldigheid"),
        Index("ux_robottoken_naam", func.lower(db.literal_column("naam")), unique=True),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    naam: Mapped[str] = mapped_column(String(100))
    prefix: Mapped[str] = mapped_column(String(8), unique=True)
    tokenhash: Mapped[str] = mapped_column(String(64))
    rechten: Mapped[list[str]] = mapped_column(ARRAY(Text))
    whitelist: Mapped[list[str]] = mapped_column(ARRAY(CIDR))
    aangemaakt_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())
    verloopt_op: Mapped[datetime] = mapped_column(Tijdstip)
    laatst_gebruikt_op: Mapped[datetime | None] = mapped_column(Tijdstip)
    ingetrokken_op: Mapped[datetime | None] = mapped_column(Tijdstip)
