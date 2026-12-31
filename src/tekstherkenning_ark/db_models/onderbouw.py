from typing import Any

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Onderbouw(Base):
    """Database fields for an onderbouw."""

    __tablename__ = "onderbouwen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    materiaal: Mapped[str] = mapped_column(Text, default="")
    materiaal_fundering: Mapped[str] = mapped_column(Text, default="")
