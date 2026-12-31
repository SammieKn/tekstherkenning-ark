from typing import Any

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Bovenbouw(Base):
    """Database fields for a bovenbouw."""

    __tablename__ = "bovenbouwen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    materiaal: Mapped[str] = mapped_column(Text, default="")
    bovenkant_deksteen_cm_tov_nap: Mapped[str | None] = mapped_column(Text)
