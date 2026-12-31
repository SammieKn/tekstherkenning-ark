from functools import partial
from typing import Self

import pandas as pd
from pydantic import computed_field

from tekstherkenning_ark.enums import NietBeschikbaar, OnverwachtResultaatType
from tekstherkenning_ark.models_new.base import NomicCsvMixin
from tekstherkenning_ark.models_new.gebrek import Scheur
from tekstherkenning_ark.models_new.linked import LinkedRecord
from tekstherkenning_ark.models_new.nomic_csv import number, required_rak_id, source_values, text
from tekstherkenning_ark.models_new.onderbouw import consecutive_palen
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Rakdeel(NomicCsvMixin, LinkedRecord):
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

    def _data_fout(self, waarde: str) -> OnverwachtResultaat:
        """Describe inconsistent source data."""
        return OnverwachtResultaat(
            rak_id=self.rak_id,
            rakdeel_name=self.rakdeel_name,
            waarde=waarde,
            onverwacht_resultaat_type=OnverwachtResultaatType.ONDERLIGGENDE_DATA_INCORRECT,
        )

    @computed_field
    @property
    def percentage_niet_functionerend_schuifhout(self) -> float | OnverwachtResultaat | None:
        """Return the percentage of affected opsluitklossen among those present."""
        if self._rak is None:
            return None
        kespen = self._on_rakdeel(self._rak.kespen)
        if any(
            isinstance(k.is_opsluitklos_aangetast, OnverwachtResultaat)
            or isinstance(k.is_opsluitklos_aanwezig, OnverwachtResultaat)
            for k in kespen
        ):
            return self._data_fout(
                "Onduidelijke staat van opsluitklossen in kesp data, kan percentage niet functionerend schuifhout "
                "niet betrouwbaar berekenen"
            )
        inconsistent = [k for k in kespen if k.is_opsluitklos_aangetast and not k.is_opsluitklos_aanwezig]
        if inconsistent:
            return self._data_fout(
                f"Tegenstrijdige data in kespen {', '.join(str(k.kesp_nummer) for k in inconsistent)}: opsluitklos is "
                "aangetast maar ook niet aanwezig. Kan percentage niet functionerend schuifhout niet betrouwbaar "
                "berekenen"
            )
        aanwezig = sum(bool(k.is_opsluitklos_aanwezig) for k in kespen)
        if not aanwezig:
            return None
        return sum(bool(k.is_opsluitklos_aangetast and k.is_opsluitklos_aanwezig) for k in kespen) / aanwezig * 100

    @computed_field
    @property
    def vijf_slechte_kespen_naast_elkaar(self) -> bool | None:
        """Return whether five kespen with consecutive numbers following another kesp are all bad."""
        if self._rak is None:
            return None
        aantal = 0
        vorige = None
        for kesp in self._on_rakdeel(self._rak.kespen):
            nummer = kesp.kesp_nummer_main
            if vorige is not None:
                aantal = aantal + 1 if nummer == vorige + 1 and kesp.is_slecht else 0
            if aantal >= 5:
                return True
            vorige = nummer
        return False

    @computed_field
    @property
    def lengte_m(self) -> float | None | OnverwachtResultaat:
        """Return the described length, or derive it from the pile distances."""
        return self.lengte_m_omschrijving or self.lengte_m_afgeleid

    @property
    def lengte_m_afgeleid(self) -> float | None | OnverwachtResultaat:
        """Return the summed hoh distances of the first pile row in meters."""
        if self._rak is None:
            return None
        palen = consecutive_palen(self._on_rakdeel(self._rak.palen))
        if isinstance(palen, OnverwachtResultaat):
            return palen
        return sum(paal.hoh_afstand_cm for paal in palen) / 100.0 if palen else None

    @computed_field
    @property
    def aantal_scheuren_per_meter(self) -> float | None:
        """Return the crack density of the bovenbouw per meter."""
        lengte = self.lengte_m
        if self._rak is None or not isinstance(lengte, (int, float)) or not lengte:
            return None
        aantal = sum(isinstance(gebrek, Scheur) for gebrek in self._gebreken_at("bovenbouw"))
        return round(aantal / lengte, 2)
