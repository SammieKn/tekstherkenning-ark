from functools import partial
from typing import Self

import pandas as pd
from pydantic import Field, computed_field, field_validator

from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar, SchoorStand
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models_new.base import BeschikbareTekst, NomicCsvMixin
from tekstherkenning_ark.models_new.gebrek import Scheur
from tekstherkenning_ark.models_new.linked import LinkedRecord
from tekstherkenning_ark.models_new.nomic_csv import boolean, enum_value, number, required_rak_id, source_values, text
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.utils import get_paal_id

logger = get_logger(__name__)


class Paal(NomicCsvMixin, LinkedRecord):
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

    @computed_field
    @property
    def paalrij_nummer(self) -> int | None:
        """Return the pile row number (P1.12 -> 12), or None if it cannot be derived."""
        try:
            return int(self.paal_nummer.split(".")[1])
        except (AttributeError, IndexError, ValueError):
            logger.warning(f"Failed to extract paalrij nummer from paal nummer {self.paal_nummer}")
            return None

    @computed_field
    @property
    def paal_nummer_main(self) -> int | None:
        """Return the main pile number (P1.12 -> 1), or None if it cannot be derived."""
        try:
            return int(self.paal_nummer.split(".")[0].replace("P", ""))
        except (AttributeError, ValueError):
            logger.warning(f"Failed to extract main nummer from paal nummer {self.paal_nummer}")
            return None

    @property
    def is_schoorpaal(self) -> bool:
        """Return whether the pile has a batter direction."""
        return self.schoor_richting in (SchoorStand.POSITIEF, SchoorStand.NEGATIEF)

    @computed_field
    @property
    def n_scheuren(self) -> int | None:
        """Return the number of cracks in this pile, or None if the pile is not linked to a rak."""
        if self._rak is None:
            return None
        return sum(
            isinstance(gebrek, Scheur) and get_paal_id(gebrek.codering or "") == self.paal_nummer
            for gebrek in self._gebreken_at("onderbouw/palen")
        )

    @computed_field
    @property
    def is_ongewenste_schoorstand(self) -> bool | None:
        """Return whether the batter direction is negative, or None without a direction."""
        if not self.schoor_richting:
            return None
        return self.schoor_richting is SchoorStand.NEGATIEF
