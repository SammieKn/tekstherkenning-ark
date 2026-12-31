from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class GebrekOmschrijving(Base):
    """Database fields for a source defect description."""

    __tablename__ = "gebrek_omschrijvingen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    is_listed: Mapped[bool] = mapped_column(Boolean, default=True)
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str] = mapped_column(Text)
    omschrijving: Mapped[str] = mapped_column(Text)
    figuurnummer: Mapped[str] = mapped_column(Text)
