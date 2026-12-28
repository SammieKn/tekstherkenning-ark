from __future__ import annotations

from typing import Any

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.gebrek import Gebrek
from tekstherkenning_ark.db_models.gebrek_omschrijving import GebrekOmschrijving


class RakBaseModel(Base):
    """Shared database fields and relations for RAK hierarchy models."""

    __tablename__ = "rak_base_models"

    id: Mapped[int] = mapped_column(primary_key=True)
    model_type: Mapped[str] = mapped_column(String(80), nullable=False)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)

    gebreksomschrijvingen: Mapped[list[GebrekOmschrijving]] = relationship(
        "GebrekOmschrijving",
        back_populates="owner",
        foreign_keys="GebrekOmschrijving.owner_id",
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

    @property
    def gebreken(self) -> list[Gebrek]:
        """Return classified defects attached to this model's source descriptions."""
        gebreken: list[Gebrek] = []
        for omschrijving in self.gebreksomschrijvingen:
            extracted_gebreken = omschrijving.extracted_gebreken
            if extracted_gebreken is None:
                raise ValueError(f"Gebrekomschrijving {omschrijving.codering!r} has not been classified yet.")
            gebreken.extend(extracted_gebreken)
        return gebreken
