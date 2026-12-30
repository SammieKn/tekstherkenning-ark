from typing import Self

import pandas as pd

from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar, SchoorStand
from tekstherkenning_ark.models_new.base import NomicCsvMixin, RakBaseModel
from tekstherkenning_ark.models_new.nomic_csv import boolean, enum_value, number, source_values, text
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Paal(NomicCsvMixin, RakBaseModel):
    """Information about a paal."""

    paal_nummer: str | OnverwachtResultaat
    diameter_haaks: int | NietBeschikbaar | OnverwachtResultaat
    diameter_parallel: int | NietBeschikbaar | OnverwachtResultaat
    diameter_gemiddeld: int | NietBeschikbaar | OnverwachtResultaat
    hoh_afstand_cm: int | NietBeschikbaar | OnverwachtResultaat
    hoh_paalnummer: str | OnverwachtResultaat
    schoor_graden: int | NietBeschikbaar | OnverwachtResultaat
    schoor_richting: SchoorStand | NietBeschikbaar | OnverwachtResultaat
    afstand_frontwand_cm: int | NietBeschikbaar | OnverwachtResultaat
    is_scheefstand: bool | NietBeschikbaar | OnverwachtResultaat
    is_paalbreuk: bool | NietBeschikbaar | OnverwachtResultaat
    is_aantasting: bool | NietBeschikbaar | OnverwachtResultaat
    aansluiting_status: AansluitingStatus | NietBeschikbaar | OnverwachtResultaat
    positionering_aansluiting_cm: str | NietBeschikbaar | OnverwachtResultaat

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a paal from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the palen table.

        Returns
        -------
        Self
            The parsed paal.
        """
        values = source_values(row)
        values.update(
            paal_nummer=text(values["paal_nummer"]),
            diameter_haaks=number(values["diameter_haaks"], "diameter_haaks"),
            diameter_parallel=number(values["diameter_parallel"], "diameter_parallel"),
            diameter_gemiddeld=number(values["diameter_gemiddeld"], "diameter_gemiddeld"),
            hoh_afstand_cm=number(values["hoh_afstand_cm"], "hoh_afstand_cm"),
            hoh_paalnummer=text(values["hoh_paalnummer"]),
            schoor_graden=number(values["schoor_graden"], "schoor_graden"),
            schoor_richting=enum_value(values["schoor_richting"], "schoor_richting", SchoorStand),
            afstand_frontwand_cm=number(values["afstand_frontwand_cm"], "afstand_frontwand_cm"),
            is_scheefstand=boolean(values["is_scheefstand"], "is_scheefstand"),
            is_paalbreuk=boolean(values["is_paalbreuk"], "is_paalbreuk"),
            is_aantasting=boolean(values["is_aantasting"], "is_aantasting"),
            aansluiting_status=enum_value(values["aansluiting_status"], "aansluiting_status", AansluitingStatus),
            positionering_aansluiting_cm=text(values["positionering_aansluiting_cm"]),
            opmerkingen=text(values.get("opmerkingen")),
        )
        return cls.model_validate(values)
