"""De gedeelde databaseverbinding en de tabellen. Modellen komen met de stories die ze nodig hebben."""

from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import CheckConstraint, DateTime, Identity, Index, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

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
    )

    id: Mapped[int] = mapped_column(Identity(), primary_key=True)
    taak: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(10))
    gestart_op: Mapped[datetime] = mapped_column(Tijdstip, server_default=func.now())
    beeindigd_op: Mapped[datetime | None] = mapped_column(Tijdstip)
    aantallen: Mapped[dict] = mapped_column(JSONB, server_default="{}")
    # Alleen een vaste omschrijving, nooit de tekst van een uitzondering (ADR-010).
    foutmelding: Mapped[str | None] = mapped_column(String(200))
