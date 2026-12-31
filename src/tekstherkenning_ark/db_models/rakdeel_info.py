from typing import Any

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class RakdeelInfo(Base):
    """Database fields for classified rakdeel information."""

    __tablename__ = "rakdeel_infos"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    rakdeel_id: Mapped[int] = mapped_column(ForeignKey("rakdelen.id"))
    bouwjaar: Mapped[str] = mapped_column(Text, default="")
    lengte_rakdeel: Mapped[str] = mapped_column(Text, default="")
    materiaal_fundering: Mapped[str] = mapped_column(Text, default="")
    materiaal_onderbouw: Mapped[str] = mapped_column(Text, default="")
    materiaal_bovenbouw: Mapped[str] = mapped_column(Text, default="")
    materiaal_vloer: Mapped[str] = mapped_column(Text, default="")
    onderloopsheidscherm: Mapped[str] = mapped_column(Text, default="")
    bovenkant_deksteen_tot_waterlijn_cm: Mapped[str] = mapped_column(Text, default="")
    bovenkant_deksteen_tot_nap_cm: Mapped[str] = mapped_column(Text, default="")
    waterlijn_tot_bovenkant_vloer_cm: Mapped[str] = mapped_column(Text, default="")
    nap_tot_bovenkant_vloer_cm: Mapped[str] = mapped_column(Text, default="")
    onderzijde_constructie_nap_cm: Mapped[str] = mapped_column(Text, default="")
    afstand_onderzijde_constructie_tot_bovenkant_vloer_cm: Mapped[str] = mapped_column(Text, default="")
