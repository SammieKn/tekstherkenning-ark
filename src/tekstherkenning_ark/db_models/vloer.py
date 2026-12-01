from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import MateriaalVloer, NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw


class Vloer(RakBaseModel):
    """Database model for a floor component."""

    __tablename__ = "vloeren"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    onderbouw_id: Mapped[int] = mapped_column(ForeignKey("onderbouwen.id"), unique=True, nullable=False)
    materiaal: Mapped[MateriaalVloer | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    bovenkant_vloer_cm_tov_nap: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_meerdere_locaties: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    onderbouw: Mapped[Onderbouw] = relationship(
        "Onderbouw",
        back_populates="vloer",
        foreign_keys=[onderbouw_id],
    )

    __mapper_args__ = {"polymorphic_identity": "vloer"}
