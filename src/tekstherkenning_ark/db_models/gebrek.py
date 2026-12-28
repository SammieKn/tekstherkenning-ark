from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.gebrek_omschrijving import GebrekOmschrijving


class GebrekMetObjectIDs:
    """Columns shared by defect types that reference a start and end object."""

    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class Gebrek(Base):
    """Base database model for classified defects."""

    __tablename__ = "gebreken"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(80), nullable=False)
    omschrijving_id: Mapped[int] = mapped_column(
        ForeignKey("gebrek_omschrijvingen.id"),
        nullable=False,
    )

    omschrijving: Mapped[GebrekOmschrijving] = relationship(
        "GebrekOmschrijving",
        back_populates="_extracted_gebreken",
        foreign_keys=[omschrijving_id],
    )

    __mapper_args__ = {
        "polymorphic_on": kind,
        "polymorphic_identity": "Gebrek",
    }
