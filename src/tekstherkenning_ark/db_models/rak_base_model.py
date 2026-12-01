from __future__ import annotations

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base


class RakBaseModel(Base):
    """Shared database fields and relations for RAK hierarchy models."""

    __tablename__ = "rak_base_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_type: Mapped[str] = mapped_column(String(80), nullable=False)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)

    gebreken: Mapped[list[Gebrek]] = relationship(
        "Gebrek",
        back_populates="owner",
        foreign_keys="Gebrek.owner_id",
        cascade="all, delete-orphan",
    )
    toestand_onderdelen: Mapped[list[ToestandOnderdeel]] = relationship(
        "ToestandOnderdeel",
        back_populates="owner",
        cascade="all, delete-orphan",
    )

    __mapper_args__ = {
        "polymorphic_on": model_type,
        "polymorphic_identity": "rak_base_model",
    }
