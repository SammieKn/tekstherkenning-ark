from functools import partial
from typing import Self

import pandas as pd
from pydantic import Field, field_validator

from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar, SchoorStand
from tekstherkenning_ark.models_new.base import BeschikbareTekst, NomicCsvMixin, RakBaseModel
from tekstherkenning_ark.models_new.nomic_csv import boolean, enum_value, number, required_rak_id, source_values, text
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
    aansluiting_status: AansluitingStatus | NietBeschikbaar | OnverwachtResultaat = Field(union_mode="left_to_right")
    positionering_aansluiting_cm: BeschikbareTekst | OnverwachtResultaat

    @field_validator("aansluiting_status", mode="before")
    @classmethod
    def normalize_aansluiting_status(cls, value: object) -> object:
        """Use the connection status for the shared NM marker."""
        if value is NietBeschikbaar.NIET_MEETBAAR:
            return AansluitingStatus.NIET_MEETBAAR
        return value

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
        rak_id = required_rak_id(values)
        parse_number = partial(number, rak_id=rak_id)
        parse_boolean = partial(boolean, rak_id=rak_id)
        parse_enum = partial(enum_value, rak_id=rak_id)
        values.update(
            paal_nummer=text(values["paal_nummer"]),
            diameter_haaks=parse_number(values["diameter_haaks"], "diameter_haaks"),
            diameter_parallel=parse_number(values["diameter_parallel"], "diameter_parallel"),
            diameter_gemiddeld=parse_number(values["diameter_gemiddeld"], "diameter_gemiddeld"),
            hoh_afstand_cm=parse_number(values["hoh_afstand_cm"], "hoh_afstand_cm"),
            hoh_paalnummer=text(values["hoh_paalnummer"]),
            schoor_graden=parse_number(values["schoor_graden"], "schoor_graden"),
            schoor_richting=parse_enum(values["schoor_richting"], "schoor_richting", SchoorStand),
            afstand_frontwand_cm=parse_number(values["afstand_frontwand_cm"], "afstand_frontwand_cm"),
            is_scheefstand=parse_boolean(values["is_scheefstand"], "is_scheefstand"),
            is_paalbreuk=parse_boolean(values["is_paalbreuk"], "is_paalbreuk"),
            is_aantasting=parse_boolean(values["is_aantasting"], "is_aantasting"),
            aansluiting_status=parse_enum(values["aansluiting_status"], "aansluiting_status", AansluitingStatus),
            positionering_aansluiting_cm=text(values["positionering_aansluiting_cm"]),
            opmerkingen=text(values.get("opmerkingen")),
        )
        return cls.model_validate(values)
