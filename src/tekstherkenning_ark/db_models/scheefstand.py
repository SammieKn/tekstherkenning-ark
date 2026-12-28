from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.gebrek import Gebrek, GebrekMetObjectIDs
from tekstherkenning_ark.enums import NietBeschikbaar


class Scheefstand(GebrekMetObjectIDs, Gebrek):
    """Database model for a leaning defect."""

    __tablename__ = "scheefstanden"

    id: Mapped[int] = mapped_column(ForeignKey("gebreken.id"), primary_key=True)
    start_scheefstand_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    eind_scheefstand_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    lengte_scheefstand_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    hoek_graden: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )

    __mapper_args__ = {"polymorphic_identity": "Scheefstand"}
