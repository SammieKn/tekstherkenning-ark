from typing import Self

import pandas as pd
from pydantic import ValidationInfo, field_validator

from tekstherkenning_ark.models_new.base import NomicCsvMixin, NomicSourceModel
from tekstherkenning_ark.models_new.nomic_csv import number, source_values
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class NomicRecord(NomicCsvMixin, NomicSourceModel):
    """An auxiliary Nomic CSV row with its original columns."""

    aantal_rakdelen: int | OnverwachtResultaat | None = None
    aantal_wijzigingen: int | float | str | None = None
    bedrijf: str | None = None
    bron_verwacht: str | None = None
    categorie: str | None = None
    inspectiedatum: str | None = None
    jaar_van_aanleg_tekst: int | float | str | None = None
    nieuw: str | int | float | bool | None = None
    objectnaam: str | None = None
    ontbrekende_items: str | None = None
    opmerkingen: str | None = None
    origineel: str | int | float | bool | None = None
    raknaam: str | None = None
    rapport_type: str | None = None
    rapportdatum: str | None = None
    rapportnummer: str | int | None = None
    reden: str | None = None
    rijen_gevonden: int | float | str | None = None
    rijen_verwacht: int | float | str | None = None
    rij_sleutel: str | None = None
    secties: str | None = None
    stadsdeel: str | None = None
    status: str | None = None
    tabel: str | None = None
    template: str | None = None
    template_versie: str | int | float | None = None
    toelichting: str | None = None
    totale_lengte_m: int | float | str | None = None
    veld: str | None = None
    versie: str | int | float | None = None
    zekerheid: str | None = None

    @field_validator("aantal_rakdelen", mode="before")
    @classmethod
    def parse_aantal_rakdelen(cls, value: object, info: ValidationInfo) -> object:
        """Parse the optional count and retain invalid values."""
        if value is None or isinstance(value, OnverwachtResultaat) or "rak_id" not in info.data:
            return value
        return number(value, "aantal_rakdelen", rak_id=info.data["rak_id"], optional=True, allow_unavailable=False)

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
