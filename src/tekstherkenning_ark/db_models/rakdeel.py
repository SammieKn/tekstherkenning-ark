from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import extra_data, number, text
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.bovenbouw import Bovenbouw
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw
    from tekstherkenning_ark.db_models.rak import Rak


class Rakdeel(Base):
    """Database model for a section within a Rak."""

    __tablename__ = "rakdelen"
    __table_args__ = (UniqueConstraint("rak_id", "rakdeel_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    rak_id: Mapped[int] = mapped_column(ForeignKey("rakken.id"), nullable=False)
    rakdeel_id: Mapped[str] = mapped_column(String, nullable=False)
    omschrijving: Mapped[str] = mapped_column(String, default="", nullable=False)
    lengte_m_omschrijving: Mapped[float | NietBeschikbaar | None] = mapped_column(JSONValue(), nullable=True)
    bouwjaar: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extracted_info: Mapped[dict[str, Any] | None] = mapped_column(JSONValue(), nullable=True)

    rak: Mapped[Rak] = relationship("Rak", back_populates="rakdelen", foreign_keys=[rak_id])
    bovenbouw: Mapped[Bovenbouw] = relationship(
        "Bovenbouw",
        back_populates="rakdeel",
        foreign_keys="Bovenbouw.rakdeel_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    onderbouw: Mapped[Onderbouw] = relationship(
        "Onderbouw",
        back_populates="rakdeel",
        foreign_keys="Onderbouw.rakdeel_id",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Rakdeel:
        """Create a Rakdeel from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return cls(
            rakdeel_id=text(row["rakdeel_id"]),
            omschrijving=text(row["omschrijving"]),
            bouwjaar=number(row.get("bouwjaar"), optional=True, allow_unavailable=False),
            lengte_m_omschrijving=number(row.get("lengte_m_omschrijving"), integer=False, optional=True),
            opmerkingen=text(row.get("opmerkingen", "")),
            extra_data=extra_data(
                row, ("rakdeel_id", "omschrijving", "bouwjaar", "lengte_m_omschrijving", "opmerkingen")
            ),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Rakdeel]:
        """Create Rakdeel objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
