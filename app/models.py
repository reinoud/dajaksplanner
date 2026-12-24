"""De gedeelde databaseverbinding en de tabellen. Modellen komen met de stories die ze nodig hebben."""

from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    LargeBinary,
    String,
    Text,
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
