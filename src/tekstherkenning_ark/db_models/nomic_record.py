from __future__ import annotations

from typing import Any

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base, JSONValue


class NomicRecord(Base):
    """Database model for an auxiliary Nomic CSV row with dynamic columns."""

    __tablename__ = "nomic_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[int | None] = mapped_column(ForeignKey("rakken.id"), nullable=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
