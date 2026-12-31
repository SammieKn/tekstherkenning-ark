from functools import partial
from typing import Self

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models_new.base import NomicCsvMixin
from tekstherkenning_ark.models_new.linked import LinkedRecord
from tekstherkenning_ark.models_new.nomic_csv import boolean, number, required_rak_id, source_values, text
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.utils import get_kesp_id

logger = get_logger(__name__)


class Kesp(NomicCsvMixin, LinkedRecord):
    """Information about a kesp."""

    kesp_nummer: str | OnverwachtResultaat
    hoogte_cm: int | NietBeschikbaar | OnverwachtResultaat
    breedte_cm: int | NietBeschikbaar | OnverwachtResultaat
    hoek_tov_lengte_as_graden: int | NietBeschikbaar | None | OnverwachtResultaat = None
    lengte_uitstekend_deel_cm: int | NietBeschikbaar | OnverwachtResultaat
    mate_inknijping_cm: int | NietBeschikbaar | None | OnverwachtResultaat = None
    indrukking_paal_in_kesp: bool | NietBeschikbaar | None | OnverwachtResultaat = None
    is_opsluitklos_aanwezig: bool | NietBeschikbaar | None | OnverwachtResultaat = None
    is_opsluitklos_aangetast: bool | NietBeschikbaar | OnverwachtResultaat
    is_vervormd: bool | NietBeschikbaar | None | OnverwachtResultaat = None
    is_aangetast: bool | NietBeschikbaar | None | OnverwachtResultaat = None

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a kesp from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the kespen table.

        Returns
        -------
        Self
            The parsed kesp.
        """
        values = source_values(row)
        rak_id = required_rak_id(values)
        parse_number = partial(number, rak_id=rak_id)
        parse_boolean = partial(boolean, rak_id=rak_id)
        values.update(
            kesp_nummer=text(values["kesp_nummer"]),
            hoogte_cm=parse_number(values["hoogte_cm"], "hoogte_cm"),
            breedte_cm=parse_number(values["breedte_cm"], "breedte_cm"),
            hoek_tov_lengte_as_graden=parse_number(
                values["hoek_tov_lengte_as_graden"], "hoek_tov_lengte_as_graden", optional=True
            ),
            lengte_uitstekend_deel_cm=parse_number(values["lengte_uitstekend_deel_cm"], "lengte_uitstekend_deel_cm"),
            mate_inknijping_cm=parse_number(values["mate_inknijping_cm"], "mate_inknijping_cm", optional=True),
            indrukking_paal_in_kesp=parse_boolean(
                values["indrukking_paal_in_kesp"], "indrukking_paal_in_kesp", optional=True
            ),
            is_opsluitklos_aanwezig=parse_boolean(
                values["is_opsluitklos_aanwezig"], "is_opsluitklos_aanwezig", optional=True
            ),
            is_opsluitklos_aangetast=parse_boolean(values["is_opsluitklos_aangetast"], "is_opsluitklos_aangetast"),
            is_vervormd=parse_boolean(values["is_vervormd"], "is_vervormd", optional=True),
            is_aangetast=parse_boolean(values["is_aangetast"], "is_aangetast", optional=True),
            opmerkingen=text(values.get("opmerkingen")),
        )
        return cls.model_validate(values)

    @property
    def is_slecht(self) -> bool:
        """Return whether the kesp is affected or has defects."""
        return bool(self.is_aangetast) or any(
            get_kesp_id(gebrek.codering or "") == self.kesp_nummer for gebrek in self._gebreken_at("onderbouw/kespen")
        )

    @property
    def kesp_nummer_main(self) -> int | None:
        """Return the number of a kesp_nummer such as K12, or None if it cannot be derived."""
        try:
            return int(self.kesp_nummer.lstrip("K"))
        except (AttributeError, ValueError):
            logger.warning(f"Failed to extract main nummer from kesp nummer {self.kesp_nummer}")
            return None
