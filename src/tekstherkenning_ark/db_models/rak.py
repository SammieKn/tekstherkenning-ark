from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import extra_data, number, text

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.boorweerstandsmeting import Boorweerstandsmeting
    from tekstherkenning_ark.db_models.houtmonster import Houtmonster
    from tekstherkenning_ark.db_models.kesp import Kesp
    from tekstherkenning_ark.db_models.nomic_record import NomicRecord
    from tekstherkenning_ark.db_models.paal import Paal
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel


class Rak(Base):
    """Database model for a quay section and its related records."""

    __tablename__ = "rakken"
    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    raknaam: Mapped[str] = mapped_column(String, nullable=False)
    totale_lengte_m: Mapped[float] = mapped_column(Float, nullable=False)

    rakdelen: Mapped[list[Rakdeel]] = relationship(
        "Rakdeel",
        back_populates="rak",
        foreign_keys="Rakdeel.rak_id",
        cascade="all, delete-orphan",
    )
    unassigned_palen: Mapped[list[Paal]] = relationship(
        "Paal",
        foreign_keys="Paal.rak_id",
        back_populates="rak",
        cascade="all, delete-orphan",
    )
    unassigned_kespen: Mapped[list[Kesp]] = relationship(
        "Kesp",
        foreign_keys="Kesp.rak_id",
        back_populates="rak",
        cascade="all, delete-orphan",
    )
    unassigned_houtmonsters: Mapped[list[Houtmonster]] = relationship(
        "Houtmonster",
        foreign_keys="Houtmonster.rak_id",
        back_populates="rak",
        cascade="all, delete-orphan",
    )
    boorweerstandsmetingen: Mapped[list[Boorweerstandsmeting]] = relationship(
        "Boorweerstandsmeting",
        back_populates="rak",
        foreign_keys="Boorweerstandsmeting.rak_id",
        cascade="all, delete-orphan",
    )
    nomic_document: Mapped[list[NomicRecord]] = relationship(
        "NomicRecord",
        primaryjoin="and_(Rak.id == NomicRecord.rak_id, NomicRecord.category == 'document')",
        foreign_keys="NomicRecord.rak_id",
        cascade="all, delete-orphan",
        overlaps="nomic_samenvattingen,nomic_wijzigingen",
    )
    nomic_samenvattingen: Mapped[list[NomicRecord]] = relationship(
        "NomicRecord",
        primaryjoin="and_(Rak.id == NomicRecord.rak_id, NomicRecord.category == 'samenvatting')",
        foreign_keys="NomicRecord.rak_id",
        cascade="all, delete-orphan",
        overlaps="nomic_document,nomic_wijzigingen",
    )
    nomic_wijzigingen: Mapped[list[NomicRecord]] = relationship(
        "NomicRecord",
        primaryjoin="and_(Rak.id == NomicRecord.rak_id, NomicRecord.category == 'wijziging')",
        foreign_keys="NomicRecord.rak_id",
        cascade="all, delete-orphan",
        overlaps="nomic_document,nomic_samenvattingen",
    )

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Rak:
        """Create a Rak from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return cls(
            raknaam=text(row["raknaam"]),
            totale_lengte_m=number(row["totale_lengte_m"], integer=False, allow_unavailable=False),
            opmerkingen=text(row.get("opmerkingen", "")),
            extra_data=extra_data(row, ("raknaam", "totale_lengte_m", "opmerkingen")),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Rak]:
        """Create Rak objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
