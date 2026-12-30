from typing import Any

from sqlalchemy import JSON, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class OnverwachtResultaat(Base):
    """Database fields for an unexpected value and its location."""

    __tablename__ = "onverwachte_resultaten"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str | None] = mapped_column(Text)
    rakdeel_id: Mapped[str | None] = mapped_column(Text)
    waarde: Mapped[Any] = mapped_column(JSON, nullable=True)
    onverwacht_resultaat_type: Mapped[str] = mapped_column(Text, default="onbekend")
    details: Mapped[str] = mapped_column(Text, default="")
    model_pad: Mapped[str | None] = mapped_column(Text)
    table_name: Mapped[str] = mapped_column(Text)
    row_id: Mapped[int] = mapped_column()
    column_name: Mapped[str] = mapped_column(Text)
