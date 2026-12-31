from typing import Any

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Kesp(Base):
    """Database fields for a kesp."""

    __tablename__ = "kespen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    kesp_nummer: Mapped[str] = mapped_column(Text)
    hoogte_cm: Mapped[str] = mapped_column(Text)
    breedte_cm: Mapped[str] = mapped_column(Text)
    hoek_tov_lengte_as_graden: Mapped[str | None] = mapped_column(Text)
    lengte_uitstekend_deel_cm: Mapped[str] = mapped_column(Text)
    mate_inknijping_cm: Mapped[str | None] = mapped_column(Text)
    indrukking_paal_in_kesp: Mapped[str | None] = mapped_column(Text)
    is_opsluitklos_aanwezig: Mapped[str | None] = mapped_column(Text)
    is_opsluitklos_aangetast: Mapped[str] = mapped_column(Text)
    is_vervormd: Mapped[str | None] = mapped_column(Text)
    is_aangetast: Mapped[str | None] = mapped_column(Text)
