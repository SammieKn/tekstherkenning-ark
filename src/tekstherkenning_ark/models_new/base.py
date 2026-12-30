from abc import ABC, abstractmethod
from typing import Self

import pandas as pd
from pydantic import BaseModel, ConfigDict


class NomicCsvMixin(ABC):
    """Dataframe import for models backed by Nomic CSV tables."""

    @classmethod
    @abstractmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create an object from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A source row.

        Returns
        -------
        Self
            The parsed object.
        """
        raise NotImplementedError

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Self]:
        """Create objects from Nomic dataframe rows.

        Parameters
        ----------
        frame : pandas.DataFrame
            Source rows.

        Returns
        -------
        list[Self]
            Parsed objects in source order.

        Raises
        ------
        ValueError
            If column names are duplicated.
        """
        if not frame.columns.is_unique:
            raise ValueError("Nomic dataframe columns must be unique")
        return [cls.from_nomic_df_row(row) for _, row in frame.iterrows()]


class SourceModel(BaseModel):
    """A flat record with optional Nomic source identifiers."""

    model_config = ConfigDict(extra="allow")

    rak_id: str | None = None
    rakdeel_id: str | None = None


class NomicSourceModel(SourceModel):
    """A source record with Nomic provenance columns."""

    bron: str | None = None
    bron_rij: str | None = None
    pagina: int | float | str | None = None


class RakBaseModel(NomicSourceModel):
    """A source record with remarks."""

    opmerkingen: str = ""
