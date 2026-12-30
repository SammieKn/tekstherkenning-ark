from typing import Self

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.base import NomicCsvMixin, NomicSourceModel
from tekstherkenning_ark.models_new.nomic_csv import source_values, text


class GebrekOmschrijving(NomicCsvMixin, NomicSourceModel):
    """An original gebrek description."""

    model_pad: str | None = None
    codering: str
    omschrijving: str
    figuurnummer: str | NietBeschikbaar

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a gebreksomschrijving from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the gebrekomschrijvingen table.

        Returns
        -------
        Self
            The parsed description.
        """
        values = source_values(row)
        values.update(
            codering=text(values["codering"]),
            omschrijving=text(values["omschrijving"]),
            figuurnummer=text(values["figuurnummer"]),
        )
        return cls.model_validate(values)
