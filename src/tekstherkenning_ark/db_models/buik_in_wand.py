from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.gebrek import Gebrek, GebrekMetObjectIDs
from tekstherkenning_ark.enums import NietBeschikbaar


class BuikInWand(GebrekMetObjectIDs, Gebrek):
    """Database model for a bulge in a wall defect."""

    __tablename__ = "buiken_in_wand"

    id: Mapped[int] = mapped_column(ForeignKey("gebreken.id"), primary_key=True)
    start_buik_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    eind_buik_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    lengte_buik_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    uitbuiking_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )

    __mapper_args__ = {"polymorphic_identity": "BuikInWand"}
