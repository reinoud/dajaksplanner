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
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

db = SQLAlchemy()

Tijdstip = DateTime(timezone=True)


class Logregel(db.Model):
    """Alleen toevoegen: de rol van web heeft geen UPDATE of DELETE (ADR-006)."""

    __tablename__ = "logregel"
    __table_args__ = (
        CheckConstraint("actor_soort IN ('account', 'token', 'taak', 'cli')", name="actor_soort"),
        Index("ix_logregel_tijdstip", "tijdstip"),
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    tijdstip: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())
    actor_soort: Mapped[str] = mapped_column(String(10))
    actor_id: Mapped[int | None]
    actor_naam: Mapped[str] = mapped_column(String(100))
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
