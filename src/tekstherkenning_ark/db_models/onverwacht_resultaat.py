from __future__ import annotations

from typing import Any

from sqlalchemy import Enum as SQLAlchemyEnum
from sqlalchemy import Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaatType


class OnverwachtResultaat(Base):
    """Database representation of an unexpected parsed value."""

    __tablename__ = "onverwachte_resultaten"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    waarde: Mapped[Any] = mapped_column(JSONValue(), nullable=False)
    onverwacht_resultaat_type: Mapped[OnverwachtResultaatType] = mapped_column(
        SQLAlchemyEnum(
            OnverwachtResultaatType,
            name="onverwacht_resultaat_type",
            native_enum=False,
            values_callable=lambda enum_type: [member.value for member in enum_type],
        ),
        default=OnverwachtResultaatType.ONBEKEND,
        nullable=False,
    )
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)
