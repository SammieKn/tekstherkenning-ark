from typing import Self

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.base import NomicCsvMixin, NomicSourceModel
from tekstherkenning_ark.models_new.nomic_csv import boolean, required_rak_id, source_values, text
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class ToestandOnderdeel(NomicCsvMixin, NomicSourceModel):
    """A component condition record."""

    model_pad: str | None = None
    onderdeel: str | None = None
    constructie_onderdeel: str
    aangetast: bool | NietBeschikbaar | OnverwachtResultaat

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a toestandsonderdeel from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the toestandsbepalingen table.

        Returns
        -------
        Self
            The parsed condition.
        """
        values = source_values(row)
        values.update(
            constructie_onderdeel=text(values["onderdeel"]).strip(),
            aangetast=boolean(values["aangetast"], "aangetast", rak_id=required_rak_id(values)),
        )
        return cls.model_validate(values)
