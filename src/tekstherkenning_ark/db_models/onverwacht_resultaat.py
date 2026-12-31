from typing import Any

from sqlalchemy import JSON, Boolean, CheckConstraint, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class OnverwachtResultaat(Base):
    """Database fields for an unexpected value and its location."""

    __tablename__ = "onverwachte_resultaten"
    __table_args__ = (
        CheckConstraint(
            "(table_name IS NULL AND row_id IS NULL AND column_name IS NULL AND rak_row_id IS NULL) OR "
            "(table_name IS NOT NULL AND table_name = 'rakken' AND row_id IS NULL AND column_name IS NOT NULL AND "
            "rak_row_id IS NOT NULL) OR "
            "(table_name IS NOT NULL AND table_name <> 'rakken' AND row_id IS NOT NULL AND "
            "column_name IS NOT NULL AND rak_row_id IS NULL)",
            name="ck_onverwacht_resultaat_location",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    waarde: Mapped[Any] = mapped_column(JSON, nullable=True)
    onverwacht_resultaat_type: Mapped[str] = mapped_column(Text, default="onbekend")
    details: Mapped[str] = mapped_column(Text, default="")
    model_pad: Mapped[str | None] = mapped_column(Text)
    table_name: Mapped[str | None] = mapped_column(Text)
    row_id: Mapped[int | None] = mapped_column()
    rak_row_id: Mapped[str | None] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    column_name: Mapped[str | None] = mapped_column(Text)
    is_listed: Mapped[bool] = mapped_column(Boolean, default=False)
