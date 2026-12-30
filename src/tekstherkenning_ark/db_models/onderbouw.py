from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pandas as pd
from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.db_models.nomic_csv import enum_value, extra_data, text
from tekstherkenning_ark.enums import MateriaalFundering, MateriaalOnderbouw, NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.kesp import Kesp
    from tekstherkenning_ark.db_models.onderloopsheidscherm import Onderloopsheidscherm
    from tekstherkenning_ark.db_models.paal import Paal
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel
    from tekstherkenning_ark.db_models.vloer import Vloer


class Onderbouw(Base):
    """Database model for the substructure of a Rakdeel."""

    __tablename__ = "onderbouwen"
    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    rakdeel_id: Mapped[int] = mapped_column(ForeignKey("rakdelen.id"), unique=True, nullable=False)
    materiaal: Mapped[MateriaalOnderbouw | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    materiaal_fundering: Mapped[MateriaalFundering | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)

    rakdeel: Mapped[Rakdeel] = relationship(
        "Rakdeel",
        back_populates="onderbouw",
        foreign_keys=[rakdeel_id],
    )
    kespen: Mapped[list[Kesp]] = relationship(
        "Kesp",
        back_populates="onderbouw",
        foreign_keys="Kesp.onderbouw_id",
        cascade="all, delete-orphan",
    )
    palen: Mapped[list[Paal]] = relationship(
        "Paal",
        back_populates="onderbouw",
        foreign_keys="Paal.onderbouw_id",
        cascade="all, delete-orphan",
    )
    vloer: Mapped[Vloer | None] = relationship(
        "Vloer",
        back_populates="onderbouw",
        foreign_keys="Vloer.onderbouw_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    onderloopsheidscherm: Mapped[Onderloopsheidscherm | None] = relationship(
        "Onderloopsheidscherm",
        back_populates="onderbouw",
        foreign_keys="Onderloopsheidscherm.onderbouw_id",
        uselist=False,
        cascade="all, delete-orphan",
    )

    @classmethod
    def from_nomic_row(cls, row: pd.Series) -> Onderbouw:
        """Create an Onderbouw from one Nomic CSV row."""
        if not row.index.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return cls(
            materiaal=enum_value(row["materiaal"], MateriaalOnderbouw),
            materiaal_fundering=enum_value(row["materiaal_fundering"], MateriaalFundering),
            opmerkingen=text(row["opmerkingen"]),
            extra_data=extra_data(row, ("materiaal", "materiaal_fundering", "opmerkingen")),
        )

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Onderbouw]:
        """Create Onderbouw objects in dataframe row order."""
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_row(row) for _, row in frame.iterrows()]
