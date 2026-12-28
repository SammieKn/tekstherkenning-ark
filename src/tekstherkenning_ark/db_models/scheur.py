from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.gebrek import Gebrek, GebrekMetObjectIDs
from tekstherkenning_ark.enums import NietBeschikbaar


class Scheur(GebrekMetObjectIDs, Gebrek):
    """Database model for a crack defect."""

    __tablename__ = "scheuren"

    id: Mapped[int] = mapped_column(ForeignKey("gebreken.id"), primary_key=True)
    afstand_van_startrak_m: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    lengte_cm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    scheurwijdte_mm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )

    __mapper_args__ = {"polymorphic_identity": "Scheur"}
