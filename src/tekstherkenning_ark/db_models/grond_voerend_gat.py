from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.gebrek import Gebrek, GebrekMetObjectIDs
from tekstherkenning_ark.enums import NietBeschikbaar


class GrondVoerendGat(GebrekMetObjectIDs, Gebrek):
    """Database model for a soil-bearing hole defect."""

    __tablename__ = "grond_voerende_gaten"

    id: Mapped[int] = mapped_column(ForeignKey("gebreken.id"), primary_key=True)
    afstand_van_startrak_m: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    breedte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    hoogte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    diepte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )

    __mapper_args__ = {"polymorphic_identity": "GrondVoerendGat"}
