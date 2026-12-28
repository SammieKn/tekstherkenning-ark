from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.gebrek import Gebrek
    from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel


class GebrekOmschrijving(Base):
    """Database model for a defect source description and its classification."""

    __tablename__ = "gebrek_omschrijvingen"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("rak_base_models.id"),
        nullable=True,
    )
    codering: Mapped[str] = mapped_column(String, nullable=False)
    omschrijving: Mapped[str] = mapped_column(Text, nullable=False)
    figuurnummer: Mapped[str | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    is_classified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    owner: Mapped[RakBaseModel | None] = relationship(
        "RakBaseModel",
        back_populates="gebreksomschrijvingen",
        foreign_keys=[owner_id],
    )
    _extracted_gebreken: Mapped[list[Gebrek]] = relationship(
        "Gebrek",
        back_populates="omschrijving",
        foreign_keys="Gebrek.omschrijving_id",
        cascade="all, delete-orphan",
    )

    @property
    def gebrek_type(self) -> str:
        """Return the model type name used by the source model."""
        return type(self).__name__

    @property
    def extracted_gebreken(self) -> list[Gebrek] | None:
        """Return classified defects, or ``None`` while classification is pending."""
        if not self.is_classified:
            return None
        return self._extracted_gebreken

    @extracted_gebreken.setter
    def extracted_gebreken(self, value: list[Gebrek] | None) -> None:
        self._extracted_gebreken = value or []
        self.is_classified = value is not None
