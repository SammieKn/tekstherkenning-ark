from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel


class ToestandOnderdeel(Base):
    """Database representation of a condition assessment for a construction part."""

    __tablename__ = "toestand_onderdelen"

    id: Mapped[int] = mapped_column(primary_key=True)
    constructie_onderdeel: Mapped[str] = mapped_column(String, nullable=False)
    aangetast: Mapped[bool | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("rak_base_models.id"), nullable=True)
    aangetast_onverwacht_resultaat_id: Mapped[int | None] = mapped_column(
        ForeignKey("onverwachte_resultaten.id"),
        nullable=True,
    )

    owner: Mapped[RakBaseModel | None] = relationship("RakBaseModel", back_populates="toestand_onderdelen")
    aangetast_onverwacht_resultaat: Mapped[OnverwachtResultaat | None] = relationship()
