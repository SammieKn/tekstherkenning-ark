from typing import Any

from sqlalchemy import JSON, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Rak(Base):
    """Scalar database fields for a rak."""

    __tablename__ = "rakken"

    raknaam: Mapped[str] = mapped_column(Text, primary_key=True)
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    totale_lengte_m: Mapped[str] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    nomic_aantal_rakdelen: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    JSONValueopmerkingen: Mapped[str | None] = mapped_column(Text)
