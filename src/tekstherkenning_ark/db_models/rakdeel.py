from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import JSONValue, PydanticJSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models.rakdeel_info import RakdeelInfo

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.bovenbouw import Bovenbouw
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw
    from tekstherkenning_ark.db_models.rak import Rak


class Rakdeel(RakBaseModel):
    """Database model for a section within a Rak."""

    __tablename__ = "rakdelen"
    __table_args__ = (UniqueConstraint("rak_id", "rakdeel_id"),)

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    rak_id: Mapped[int] = mapped_column(ForeignKey("rakken.id"), nullable=False)
    rakdeel_id: Mapped[str] = mapped_column(String, nullable=False)
    omschrijving: Mapped[str] = mapped_column(String, default="", nullable=False)
    lengte_m_omschrijving: Mapped[float | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    bouwjaar: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extracted_info: Mapped[RakdeelInfo | None] = mapped_column(PydanticJSONValue(RakdeelInfo), nullable=True)

    rak: Mapped[Rak] = relationship("Rak", back_populates="rakdelen", foreign_keys=[rak_id])
    bovenbouw: Mapped[Bovenbouw] = relationship(
        "Bovenbouw",
        back_populates="rakdeel",
        foreign_keys="Bovenbouw.rakdeel_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    onderbouw: Mapped[Onderbouw] = relationship(
        "Onderbouw",
        back_populates="rakdeel",
        foreign_keys="Onderbouw.rakdeel_id",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __mapper_args__ = {"polymorphic_identity": "rakdeel"}
