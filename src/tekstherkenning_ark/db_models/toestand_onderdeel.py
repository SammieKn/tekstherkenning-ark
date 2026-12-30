from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import boolean, extra_data, text
from tekstherkenning_ark.db_models.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.enums import NietBeschikbaar


class ToestandOnderdeel(Base):
    """Database representation of a condition assessment for a construction part."""

    __tablename__ = "toestand_onderdelen"

    id: Mapped[int] = mapped_column(primary_key=True)
    constructie_onderdeel: Mapped[str] = mapped_column(String, nullable=False)
    aangetast: Mapped[bool | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    aangetast_onverwacht_resultaat_id: Mapped[int | None] = mapped_column(
        ForeignKey("onverwachte_resultaten.id"),
        nullable=True,
    )

    aangetast_onverwacht_resultaat: Mapped[OnverwachtResultaat | None] = relationship()

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> ToestandOnderdeel:
        """Create a ToestandOnderdeel from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return cls(
            constructie_onderdeel=text(row["onderdeel"]).strip(),
            aangetast=boolean(row["aangetast"]),
            extra_data=extra_data(row, ("onderdeel", "aangetast")),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[ToestandOnderdeel]:
        """Create ToestandOnderdeel objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
