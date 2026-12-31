from typing import Any

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Boorweerstandsmeting(Base):
    """Database fields for a boorweerstandsmeting."""

    __tablename__ = "boorweerstandsmetingen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    rakdeel_name: Mapped[str] = mapped_column(Text)
    bron: Mapped[str] = mapped_column(Text)
    bron_rij: Mapped[str] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    codering: Mapped[str] = mapped_column(Text)
    rak_code: Mapped[str] = mapped_column(Text)
    paal_nummer: Mapped[str] = mapped_column(Text)
    bma_nummer: Mapped[str] = mapped_column(Text)
    diameter_paal_mm: Mapped[str] = mapped_column(Text)
    hoogte_onder_nap_cm: Mapped[str] = mapped_column(Text)
    hoogte_tov_onderzijde_fundering_cm: Mapped[str] = mapped_column(Text)
    datum_meting: Mapped[str] = mapped_column(Text)
    resultaat_tekst: Mapped[str] = mapped_column(Text)
