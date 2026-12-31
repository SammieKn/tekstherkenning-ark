from functools import partial
from typing import Self

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.base import NomicCsvMixin, RakBaseModel
from tekstherkenning_ark.models_new.nomic_csv import number, required_rak_id, source_values, text
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Rakdeel(NomicCsvMixin, RakBaseModel):
    """A rakdeel and its construction description."""

    rakdeel_name: str | OnverwachtResultaat
    omschrijving: str | OnverwachtResultaat = ""
    lengte_m_omschrijving: float | NietBeschikbaar | None | OnverwachtResultaat = None
    bouwjaar: int | None | OnverwachtResultaat = None

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a rakdeel from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the constructieomschrijvingen table.

        Returns
        -------
        Self
            The parsed rakdeel.
        """
        values = source_values(row)
        parse_number = partial(number, rak_id=required_rak_id(values))
        values.update(
            rakdeel_name=text(values["rakdeel_name"]),
            omschrijving=text(values["omschrijving"]),
            bouwjaar=parse_number(values.get("bouwjaar"), "bouwjaar", optional=True, allow_unavailable=False),
            lengte_m_omschrijving=parse_number(
                values.get("lengte_m_omschrijving"), "lengte_m_omschrijving", integer=False, optional=True
            ),
            opmerkingen=text(values.get("opmerkingen")),
        )
        return cls.model_validate(values)
