from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, Float, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.enums import MateriaalVloer, NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw


class Vloer(Base):
    """Database model for a floor component."""

    __tablename__ = "vloeren"

    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    onderbouw_id: Mapped[int] = mapped_column(ForeignKey("onderbouwen.id"), unique=True, nullable=False)
    materiaal: Mapped[MateriaalVloer | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    bovenkant_vloer_cm_tov_nap: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_meerdere_locaties: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    onderbouw: Mapped[Onderbouw] = relationship(
        "Onderbouw",
        back_populates="vloer",
        foreign_keys=[onderbouw_id],
    )
