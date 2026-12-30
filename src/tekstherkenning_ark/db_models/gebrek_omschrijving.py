from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import extra_data, text
from tekstherkenning_ark.enums import NietBeschikbaar


class GebrekOmschrijving(Base):
    """Database model for a defect source description and its classification."""

    __tablename__ = "gebrek_omschrijvingen"

    id: Mapped[int] = mapped_column(primary_key=True)
    codering: Mapped[str] = mapped_column(String, nullable=False)
    omschrijving: Mapped[str] = mapped_column(Text, nullable=False)
    figuurnummer: Mapped[str | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    is_classified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> GebrekOmschrijving:
        """Create a GebrekOmschrijving from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return cls(
            codering=text(row["codering"]),
            omschrijving=text(row["omschrijving"]),
            figuurnummer=text(row["figuurnummer"]),
            is_classified=False,
            extra_data=extra_data(row, ("codering", "omschrijving", "figuurnummer")),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[GebrekOmschrijving]:
        """Create GebrekOmschrijving objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
