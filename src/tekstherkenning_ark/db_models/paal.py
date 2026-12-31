from typing import Any

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Paal(Base):
    """Database fields for a paal."""

    __tablename__ = "palen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    paal_nummer: Mapped[str] = mapped_column(Text)
    diameter_haaks: Mapped[str] = mapped_column(Text)
    diameter_parallel: Mapped[str] = mapped_column(Text)
    diameter_gemiddeld: Mapped[str] = mapped_column(Text)
    hoh_afstand_cm: Mapped[str] = mapped_column(Text)
    hoh_paalnummer: Mapped[str] = mapped_column(Text)
    schoor_graden: Mapped[str] = mapped_column(Text)
    schoor_richting: Mapped[str] = mapped_column(Text)
    afstand_frontwand_cm: Mapped[str] = mapped_column(Text)
    is_scheefstand: Mapped[str] = mapped_column(Text)
    is_paalbreuk: Mapped[str] = mapped_column(Text)
    is_aantasting: Mapped[str] = mapped_column(Text)
    aansluiting_status: Mapped[str] = mapped_column(Text)
    positionering_aansluiting_cm: Mapped[str] = mapped_column(Text)
