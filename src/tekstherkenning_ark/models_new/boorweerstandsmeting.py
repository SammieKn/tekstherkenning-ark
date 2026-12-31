from functools import partial
from typing import Self

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.base import NomicCsvMixin, RakBaseModel
from tekstherkenning_ark.models_new.nomic_csv import number, required_rak_id, source_values, text
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Boorweerstandsmeting(NomicCsvMixin, RakBaseModel):
    """A drill resistance measurement."""

    rakdeel_name: str | OnverwachtResultaat
    codering: str | OnverwachtResultaat
    rak_code: str | OnverwachtResultaat
    paal_nummer: str | OnverwachtResultaat
    bma_nummer: str | OnverwachtResultaat
    diameter_paal_mm: int | NietBeschikbaar | OnverwachtResultaat
    hoogte_onder_nap_cm: int | NietBeschikbaar | OnverwachtResultaat
    hoogte_tov_onderzijde_fundering_cm: int | NietBeschikbaar | OnverwachtResultaat
    datum_meting: str | OnverwachtResultaat
    resultaat_tekst: str | OnverwachtResultaat
    bron: str | OnverwachtResultaat
    bron_rij: str | OnverwachtResultaat

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a boorweerstandsmeting from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the boorweerstandsmetingen table.

        Returns
        -------
        Self
            The parsed measurement.
        """
        values = source_values(row)
        parse_number = partial(number, rak_id=required_rak_id(values))
        values.update(
            rakdeel_name=text(values["rakdeel_name"]),
            codering=text(values["codering"]),
            rak_code=text(values["rak_code"]),
            paal_nummer=text(values["paal_nummer"]),
            bma_nummer=text(values["bma_nummer"]),
            diameter_paal_mm=parse_number(values["diameter_paal_mm"], "diameter_paal_mm"),
            hoogte_onder_nap_cm=parse_number(values["hoogte_onder_nap_cm"], "hoogte_onder_nap_cm"),
            hoogte_tov_onderzijde_fundering_cm=parse_number(
                values["hoogte_tov_onderzijde_fundering_cm"], "hoogte_tov_onderzijde_fundering_cm"
            ),
            datum_meting=text(values["datum_meting"]),
            resultaat_tekst=text(values["resultaat_tekst"]),
            bron=text(values["bron"]),
            bron_rij=text(values["bron_rij"]),
            opmerkingen=text(values.get("opmerkingen")),
        )
        return cls.model_validate(values)
