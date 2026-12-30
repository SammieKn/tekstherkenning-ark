from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import ForeignKey, ForeignKeyConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import extra_data, number, text
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.rak import Rak
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel


class Boorweerstandsmeting(Base):
    """Database model for a bore-resistance measurement."""

    __tablename__ = "boorweerstandsmetingen"
    __table_args__ = (
        ForeignKeyConstraint(
            ["rak_id", "rakdeel_id"],
            ["rakdelen.rak_id", "rakdelen.rakdeel_id"],
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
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
        overlaps="rak,boorweerstandsmetingen",
    )

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Boorweerstandsmeting:
        """Create a Boorweerstandsmeting from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        fields = (
            "codering",
            "rak_code",
            "paal_nummer",
            "bma_nummer",
            "diameter_paal_mm",
            "hoogte_onder_nap_cm",
            "hoogte_tov_onderzijde_fundering_cm",
            "datum_meting",
            "resultaat_tekst",
            "pagina",
            "bron",
            "bron_rij",
            "opmerkingen",
        )
        return cls(
            codering=text(row["codering"]),
            rak_code=text(row["rak_code"]),
            paal_nummer=text(row["paal_nummer"]),
            bma_nummer=text(row["bma_nummer"]),
            diameter_paal_mm=number(row["diameter_paal_mm"]),
            hoogte_onder_nap_cm=number(row["hoogte_onder_nap_cm"]),
            hoogte_tov_onderzijde_fundering_cm=number(row["hoogte_tov_onderzijde_fundering_cm"]),
            datum_meting=text(row["datum_meting"]),
            resultaat_tekst=text(row["resultaat_tekst"]),
            pagina=number(row["pagina"]),
            bron=text(row["bron"]),
            bron_rij=text(row["bron_rij"]),
            opmerkingen=text(row.get("opmerkingen", "")),
            extra_data=extra_data(row, fields),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Boorweerstandsmeting]:
        """Create Boorweerstandsmeting objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
