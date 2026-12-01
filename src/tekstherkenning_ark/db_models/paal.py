from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Enum as SQLAlchemyEnum
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar, SchoorStand

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.houtmonster import Houtmonster
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw
    from tekstherkenning_ark.db_models.onverwacht_resultaat import OnverwachtResultaat
    from tekstherkenning_ark.db_models.rak import Rak


class Paal(RakBaseModel):
    """Database model for a foundation pile."""

    __tablename__ = "palen"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    onderbouw_id: Mapped[int | None] = mapped_column(ForeignKey("onderbouwen.id"), nullable=True)
    rak_id: Mapped[int | None] = mapped_column(ForeignKey("rakken.id"), nullable=True)
    paal_nummer: Mapped[str] = mapped_column(String, nullable=False)
    diameter_haaks: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    diameter_parallel: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    diameter_gemiddeld: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    hoh_afstand_cm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    hoh_paalnummer: Mapped[str] = mapped_column(String, nullable=False)
    schoor_graden: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    schoor_richting: Mapped[SchoorStand | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    afstand_frontwand_cm: Mapped[int | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    is_scheefstand: Mapped[bool | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    is_paalbreuk: Mapped[bool | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    is_aantasting: Mapped[bool | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    aansluiting_status: Mapped[AansluitingStatus | None] = mapped_column(
        SQLAlchemyEnum(
            AansluitingStatus,
            name="aansluiting_status",
            native_enum=False,
            values_callable=lambda enum_type: [member.value for member in enum_type],
        ),
        nullable=True,
    )
    aansluiting_status_onverwacht_resultaat_id: Mapped[int | None] = mapped_column(
        ForeignKey("onverwachte_resultaten.id"),
        nullable=True,
    )
    positionering_aansluiting_cm: Mapped[str | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)

    onderbouw: Mapped[Onderbouw | None] = relationship(
        "Onderbouw",
        back_populates="palen",
        foreign_keys=[onderbouw_id],
    )
    rak: Mapped[Rak | None] = relationship("Rak", back_populates="unassigned_palen", foreign_keys=[rak_id])
    houtmonsters: Mapped[list[Houtmonster]] = relationship(
        "Houtmonster",
        back_populates="paal",
        foreign_keys="Houtmonster.paal_id",
        cascade="all, delete-orphan",
    )
    aansluiting_status_onverwacht_resultaat: Mapped[OnverwachtResultaat | None] = relationship()

    __mapper_args__ = {"polymorphic_identity": "paal"}
