from __future__ import annotations

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import NietBeschikbaar


class Gebrek(Base):
    """Base database model for defects and their shared attributes."""

    __tablename__ = "gebreken"

    id: Mapped[int] = mapped_column(primary_key=True)
    gebrek_type: Mapped[str] = mapped_column(String(80), nullable=False)
    codering: Mapped[str] = mapped_column(String, nullable=False)
    omschrijving: Mapped[str] = mapped_column(Text, nullable=False)
    figuurnummer: Mapped[str | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    extra_data: Mapped[dict[str, object]] = mapped_column(JSONValue(), default=dict, nullable=False)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("rak_base_models.id"), nullable=True)

    owner: Mapped[RakBaseModel | None] = relationship(
        "RakBaseModel",
        back_populates="gebreken",
        foreign_keys=[owner_id],
    )

    __mapper_args__ = {
        "polymorphic_on": gebrek_type,
        "polymorphic_identity": "gebrek",
    }
