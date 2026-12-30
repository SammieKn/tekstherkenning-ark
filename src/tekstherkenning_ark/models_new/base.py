from abc import ABC, abstractmethod
from typing import Annotated, Self

import pandas as pd
from pydantic import Field, ValidationInfo, field_validator

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.models_new.source import SourceModel

BeschikbareTekst = Annotated[NietBeschikbaar | str, Field(union_mode="left_to_right")]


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


class NomicSourceModel(SourceModel):
    """A source record with Nomic provenance columns."""

    bron: str | None = None
    bron_rij: str | None = None
    pagina: int | OnverwachtResultaat | None = None

    @field_validator("pagina", mode="before")
    @classmethod
    def parse_pagina(cls, value: object, info: ValidationInfo) -> object:
        """Parse a page number while preserving invalid values."""
        if value is None or isinstance(value, OnverwachtResultaat) or "rak_id" not in info.data:
            return value
        from tekstherkenning_ark.models_new.nomic_csv import number

        return number(value, "pagina", optional=True, allow_unavailable=False, rak_id=info.data["rak_id"])


class RakBaseModel(NomicSourceModel):
    """A source record with remarks."""

    opmerkingen: str = ""
