from functools import partial
from typing import Self

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.base import NomicCsvMixin, RakBaseModel
from tekstherkenning_ark.models_new.nomic_csv import boolean, number, required_rak_id, source_values, text
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Houtmonster(NomicCsvMixin, RakBaseModel):
    """Information about a houtmonster."""

    codering: str | OnverwachtResultaat
    rak_code: str | OnverwachtResultaat
    paal_nummer: str | OnverwachtResultaat
    houtmonster_code: str | OnverwachtResultaat
    diameter_paal_ter_hoogte_houtmonster_mm: int | NietBeschikbaar | None | OnverwachtResultaat = None
    hoogte_onder_nap_cm: int | NietBeschikbaar | None | OnverwachtResultaat = None
    hoogte_tov_onderzijde_fundering_cm: int | NietBeschikbaar | None | OnverwachtResultaat = None
    is_wankant_aanwezig: bool | NietBeschikbaar | None | OnverwachtResultaat = None
    datum_monstername: str | None | OnverwachtResultaat = None
    is_aangetast: bool | NietBeschikbaar | None | OnverwachtResultaat = None
    stichtingjaar: int | NietBeschikbaar | None | OnverwachtResultaat = None

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a houtmonster from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the houtmonsters table.

        Returns
        -------
        Self
            The parsed houtmonster.
        """
        values = source_values(row)
        rak_id = required_rak_id(values)
        parse_number = partial(number, rak_id=rak_id)
        parse_boolean = partial(boolean, rak_id=rak_id)
        values.update(
            codering=text(values["codering"]),
            rak_code=text(values["rak_code"]),
            paal_nummer=text(values["paal_nummer"]),
            houtmonster_code=text(values["houtmonster_code"]),
            diameter_paal_ter_hoogte_houtmonster_mm=parse_number(
                values["diameter_paal_ter_hoogte_houtmonster_mm"],
                "diameter_paal_ter_hoogte_houtmonster_mm",
                optional=True,
            ),
            hoogte_onder_nap_cm=parse_number(values["hoogte_onder_nap_cm"], "hoogte_onder_nap_cm", optional=True),
            hoogte_tov_onderzijde_fundering_cm=parse_number(
                values["hoogte_tov_onderzijde_fundering_cm"], "hoogte_tov_onderzijde_fundering_cm", optional=True
            ),
            is_wankant_aanwezig=parse_boolean(values["is_wankant_aanwezig"], "is_wankant_aanwezig", optional=True),
            datum_monstername=text(values["datum_monstername"]) or None,
            is_aangetast=parse_boolean(values["is_aangetast"], "is_aangetast", optional=True),
            stichtingjaar=parse_number(values["stichtingjaar"], "stichtingjaar", optional=True),
            opmerkingen=text(values.get("opmerkingen")),
        )
        return cls.model_validate(values)
