from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import boolean, extra_data, number, text

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.paal import Paal
    from tekstherkenning_ark.db_models.rak import Rak


class Houtmonster(Base):
    """Database model for a wood sample."""

    __tablename__ = "houtmonsters"
    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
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

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Houtmonster:
        """Create a Houtmonster from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        fields = (
            "codering",
            "rak_code",
            "paal_nummer",
            "houtmonster_code",
            "diameter_paal_ter_hoogte_houtmonster_mm",
            "hoogte_onder_nap_cm",
            "hoogte_tov_onderzijde_fundering_cm",
            "is_wankant_aanwezig",
            "datum_monstername",
            "is_aangetast",
            "stichtingjaar",
            "opmerkingen",
        )
        return cls(
            codering=text(row["codering"]),
            rak_code=text(row["rak_code"]),
            paal_nummer=text(row["paal_nummer"]),
            houtmonster_code=text(row["houtmonster_code"]),
            diameter_paal_ter_hoogte_houtmonster_mm=number(
                row["diameter_paal_ter_hoogte_houtmonster_mm"], optional=True, allow_unavailable=False
            ),
            hoogte_onder_nap_cm=number(row["hoogte_onder_nap_cm"], optional=True, allow_unavailable=False),
            hoogte_tov_onderzijde_fundering_cm=number(
                row["hoogte_tov_onderzijde_fundering_cm"], optional=True, allow_unavailable=False
            ),
            is_wankant_aanwezig=boolean(row["is_wankant_aanwezig"], optional=True, allow_unavailable=False),
            datum_monstername=text(row["datum_monstername"]) or None,
            is_aangetast=boolean(row["is_aangetast"], optional=True, allow_unavailable=False),
            stichtingjaar=number(row["stichtingjaar"], optional=True, allow_unavailable=False),
            opmerkingen=text(row["opmerkingen"]),
            extra_data=extra_data(row, fields),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Houtmonster]:
        """Create Houtmonster objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
