from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw
    from tekstherkenning_ark.db_models.rak import Rak


class Kesp(RakBaseModel):
    """Database model for a crossbeam."""

    __tablename__ = "kespen"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    onderbouw_id: Mapped[int | None] = mapped_column(ForeignKey("onderbouwen.id"), nullable=True)
    rak_id: Mapped[int | None] = mapped_column(ForeignKey("rakken.id"), nullable=True)
    kesp_nummer: Mapped[str] = mapped_column(String, nullable=False)
    hoogte_cm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    breedte_cm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    hoek_tov_lengte_as_graden: Mapped[int | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    lengte_uitstekend_deel_cm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    mate_inknijping_cm: Mapped[int | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    indrukking_paal_in_kesp: Mapped[bool | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    is_opsluitklos_aanwezig: Mapped[bool | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    is_opsluitklos_aangetast: Mapped[bool | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    is_vervormd: Mapped[bool | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    is_aangetast: Mapped[bool | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)

    onderbouw: Mapped[Onderbouw | None] = relationship(
        "Onderbouw",
        back_populates="kespen",
        foreign_keys=[onderbouw_id],
    )
    rak: Mapped[Rak | None] = relationship("Rak", back_populates="unassigned_kespen", foreign_keys=[rak_id])

    __mapper_args__ = {"polymorphic_identity": "kesp"}
