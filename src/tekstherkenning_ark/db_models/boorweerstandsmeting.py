from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, ForeignKeyConstraint, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.rak import Rak
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel


class Boorweerstandsmeting(RakBaseModel):
    """Database model for a bore-resistance measurement."""

    __tablename__ = "boorweerstandsmetingen"
    __table_args__ = (
        ForeignKeyConstraint(
            ["rak_id", "rakdeel_id"],
            ["rakdelen.rak_id", "rakdelen.rakdeel_id"],
        ),
    )

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    rak_id: Mapped[int] = mapped_column(ForeignKey("rakken.id"), nullable=False)
    rakdeel_id: Mapped[str] = mapped_column(String, nullable=False)
    codering: Mapped[str] = mapped_column(String, nullable=False)
    rak_code: Mapped[str] = mapped_column(String, nullable=False)
    paal_nummer: Mapped[str] = mapped_column(String, nullable=False)
    bma_nummer: Mapped[str] = mapped_column(String, nullable=False)
    diameter_paal_mm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    hoogte_onder_nap_cm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    hoogte_tov_onderzijde_fundering_cm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    datum_meting: Mapped[str] = mapped_column(String, nullable=False)
    resultaat_tekst: Mapped[str] = mapped_column(String, nullable=False)
    pagina: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    bron: Mapped[str] = mapped_column(String, nullable=False)
    bron_rij: Mapped[str] = mapped_column(String, nullable=False)

    rak: Mapped[Rak] = relationship(
        "Rak",
        back_populates="boorweerstandsmetingen",
        foreign_keys=[rak_id],
    )
    rakdeel: Mapped[Rakdeel] = relationship(
        "Rakdeel",
        foreign_keys=[rak_id, rakdeel_id],
    )

    __mapper_args__ = {"polymorphic_identity": "boorweerstandsmeting"}
