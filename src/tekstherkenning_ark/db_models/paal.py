from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import Enum as SQLAlchemyEnum
from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import boolean, enum_value, extra_data, number, text
from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar, SchoorStand

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.houtmonster import Houtmonster
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw
    from tekstherkenning_ark.db_models.onverwacht_resultaat import OnverwachtResultaat
    from tekstherkenning_ark.db_models.rak import Rak


class Paal(Base):
    """Database model for a foundation pile."""

    __tablename__ = "palen"
    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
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

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Paal:
        """Create a Paal from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        fields = (
            "paal_nummer",
            "diameter_haaks",
            "diameter_parallel",
            "diameter_gemiddeld",
            "hoh_afstand_cm",
            "hoh_paalnummer",
            "schoor_graden",
            "schoor_richting",
            "afstand_frontwand_cm",
            "is_scheefstand",
            "is_paalbreuk",
            "is_aantasting",
            "aansluiting_status",
            "positionering_aansluiting_cm",
            "opmerkingen",
        )
        return cls(
            paal_nummer=text(row["paal_nummer"]),
            diameter_haaks=number(row["diameter_haaks"]),
            diameter_parallel=number(row["diameter_parallel"]),
            diameter_gemiddeld=number(row["diameter_gemiddeld"]),
            hoh_afstand_cm=number(row["hoh_afstand_cm"]),
            hoh_paalnummer=text(row["hoh_paalnummer"]),
            schoor_graden=number(row["schoor_graden"]),
            schoor_richting=enum_value(row["schoor_richting"], SchoorStand),
            afstand_frontwand_cm=number(row["afstand_frontwand_cm"]),
            is_scheefstand=boolean(row["is_scheefstand"]),
            is_paalbreuk=boolean(row["is_paalbreuk"]),
            is_aantasting=boolean(row["is_aantasting"]),
            aansluiting_status=enum_value(
                row["aansluiting_status"], AansluitingStatus, optional=True, allow_unavailable=False
            ),
            positionering_aansluiting_cm=text(row["positionering_aansluiting_cm"]),
            opmerkingen=text(row["opmerkingen"]),
            extra_data=extra_data(row, fields),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Paal]:
        """Create Paal objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
