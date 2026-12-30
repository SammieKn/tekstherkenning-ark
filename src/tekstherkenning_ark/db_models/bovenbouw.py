from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import Float, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import enum_value, extra_data, number, text
from tekstherkenning_ark.enums import MateriaalBovenbouw, NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel


class Bovenbouw(Base):
    """Database model for the superstructure of a Rakdeel."""

    __tablename__ = "bovenbouwen"
    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    rakdeel_id: Mapped[int] = mapped_column(ForeignKey("rakdelen.id"), unique=True, nullable=False)
    materiaal: Mapped[MateriaalBovenbouw | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    bovenkant_deksteen_cm_tov_nap: Mapped[float | None] = mapped_column(Float, nullable=True)

    rakdeel: Mapped[Rakdeel] = relationship(
        "Rakdeel",
        back_populates="bovenbouw",
        foreign_keys=[rakdeel_id],
    )

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Bovenbouw:
        """Create a Bovenbouw from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return cls(
            materiaal=enum_value(row["materiaal"], MateriaalBovenbouw),
            bovenkant_deksteen_cm_tov_nap=number(
                row["bovenkant_deksteen_cm_tov_nap"], integer=False, optional=True, allow_unavailable=False
            ),
            opmerkingen=text(row["opmerkingen"]),
            extra_data=extra_data(row, ("materiaal", "bovenkant_deksteen_cm_tov_nap", "opmerkingen")),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Bovenbouw]:
        """Create Bovenbouw objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
