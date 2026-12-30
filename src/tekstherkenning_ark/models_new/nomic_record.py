from typing import Self

import pandas as pd
from pydantic import BaseModel, ConfigDict

from tekstherkenning_ark.models_new.base import NomicCsvMixin
from tekstherkenning_ark.models_new.nomic_csv import source_values


class NomicRecord(NomicCsvMixin, BaseModel):
    """An auxiliary Nomic CSV row with its original columns."""

    model_config = ConfigDict(extra="allow")

    rakdeel_id: str | None = None

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create an auxiliary record from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from an auxiliary Nomic table.

        Returns
        -------
        Self
            The source record.
        """
        return cls.model_validate(source_values(row))
