from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.paal import Paal
    from tekstherkenning_ark.db_models.rak import Rak


class Houtmonster(RakBaseModel):
    """Database model for a wood sample."""

    __tablename__ = "houtmonsters"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    paal_id: Mapped[int | None] = mapped_column(ForeignKey("palen.id"), nullable=True)
    rak_id: Mapped[int | None] = mapped_column(ForeignKey("rakken.id"), nullable=True)
    codering: Mapped[str] = mapped_column(String, nullable=False)
    rak_code: Mapped[str] = mapped_column(String, nullable=False)
    paal_nummer: Mapped[str] = mapped_column(String, nullable=False)
    houtmonster_code: Mapped[str] = mapped_column(String, nullable=False)
    diameter_paal_ter_hoogte_houtmonster_mm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hoogte_onder_nap_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hoogte_tov_onderzijde_fundering_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_wankant_aanwezig: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    datum_monstername: Mapped[str | None] = mapped_column(String, nullable=True)
    is_aangetast: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    stichtingjaar: Mapped[int | None] = mapped_column(Integer, nullable=True)

    paal: Mapped[Paal | None] = relationship("Paal", back_populates="houtmonsters", foreign_keys=[paal_id])
    rak: Mapped[Rak | None] = relationship(
        "Rak",
        back_populates="unassigned_houtmonsters",
        foreign_keys=[rak_id],
    )

    __mapper_args__ = {"polymorphic_identity": "houtmonster"}
