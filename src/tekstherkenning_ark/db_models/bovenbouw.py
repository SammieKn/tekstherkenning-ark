from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import MateriaalBovenbouw, NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel


class Bovenbouw(RakBaseModel):
    """Database model for the superstructure of a Rakdeel."""

    __tablename__ = "bovenbouwen"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    rakdeel_id: Mapped[int] = mapped_column(ForeignKey("rakdelen.id"), unique=True, nullable=False)
    materiaal: Mapped[MateriaalBovenbouw | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    bovenkant_deksteen_cm_tov_nap: Mapped[float | None] = mapped_column(Float, nullable=True)

    rakdeel: Mapped[Rakdeel] = relationship(
        "Rakdeel",
        back_populates="bovenbouw",
        foreign_keys=[rakdeel_id],
    )

    __mapper_args__ = {"polymorphic_identity": "bovenbouw"}
