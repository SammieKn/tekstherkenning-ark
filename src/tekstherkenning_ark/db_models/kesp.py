from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import boolean, extra_data, number, text
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw
    from tekstherkenning_ark.db_models.rak import Rak


class Kesp(Base):
    """Database model for a crossbeam."""

    __tablename__ = "kespen"
    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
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

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Kesp:
        """Create a Kesp from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        fields = (
            "kesp_nummer",
            "hoogte_cm",
            "breedte_cm",
            "hoek_tov_lengte_as_graden",
            "lengte_uitstekend_deel_cm",
            "mate_inknijping_cm",
            "indrukking_paal_in_kesp",
            "is_opsluitklos_aanwezig",
            "is_opsluitklos_aangetast",
            "is_vervormd",
            "is_aangetast",
            "opmerkingen",
        )
        return cls(
            kesp_nummer=text(row["kesp_nummer"]),
            hoogte_cm=number(row["hoogte_cm"]),
            breedte_cm=number(row["breedte_cm"]),
            hoek_tov_lengte_as_graden=number(row["hoek_tov_lengte_as_graden"], optional=True),
            lengte_uitstekend_deel_cm=number(row["lengte_uitstekend_deel_cm"]),
            mate_inknijping_cm=number(row["mate_inknijping_cm"], optional=True),
            indrukking_paal_in_kesp=boolean(row["indrukking_paal_in_kesp"], optional=True),
            is_opsluitklos_aanwezig=boolean(row["is_opsluitklos_aanwezig"], optional=True),
            is_opsluitklos_aangetast=boolean(row["is_opsluitklos_aangetast"]),
            is_vervormd=boolean(row["is_vervormd"], optional=True),
            is_aangetast=boolean(row["is_aangetast"], optional=True),
            opmerkingen=text(row["opmerkingen"]),
            extra_data=extra_data(row, fields),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Kesp]:
        """Create Kesp objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
