from __future__ import annotations

from pathlib import Path

import pandas as pd

from tekstherkenning_ark import constants
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv
from tekstherkenning_ark.models.rak_base_model import RakBaseModel

logger = get_logger(__name__)


class Kesp(RakBaseModel):
    """Kesp.

    Attributes:
        kesp_nummer: Uniek nummer van de kesp.
        hoogte_cm: Hoogte van de kesp in centimeters.
        breedte_cm: Breedte van de kesp in centimeters.
        hoek_tov_lengte_as_graden: Hoek die de kesp maakt met de lengte-as van de frontwand, in graden.
        lengte_uitstekend_deel_cm: Lengte van het uitstekende deel van de kesp ten opzichte van de voorzijde van de frontwand, in centimeters.
        mate_inknijping_cm: Mate van inknijping ten opzichte van de oorspronkelijke staat, in centimeters.
        indrukking_paal_in_kesp: Indicatie of er indrukking van de funderingspaal in de kesp is.
        is_opsluitklos_aanwezig: Indicatie of een opsluitklos aanwezig is.
        is_opsluitklos_aangetast: Indicatie of de opsluitklos aangetast is.
        is_vervormd: Indicatie of er vervorming van de kesp is vastgesteld.
        is_aangetast: Indicatie of er aantasting van de kesp is vastgesteld.
        gebreken: Lijst van gebreken (inherited from RakBaseModel).
        opmerkingen: Eventuele opmerkingen (inherited from RakBaseModel).

    Properties (berekend):
        is_slecht: Indicatie of de kesp als 'slecht' wordt beschouwd (aangetast of met gebreken).
        kesp_nummer_main: Hoofdnummer van de kesp.
    """

    # Te vinden in Bijlage 3, kolom 'Kespnummer'.
    kesp_nummer: str
    # Te vinden in Bijlage 3, kolom 'Hoogte'.
    hoogte_cm: int | NietBeschikbaar
    # Te vinden in Bijlage 3, kolom 'Breedte'.
    breedte_cm: int | NietBeschikbaar
    # Te vinden in Bijlage 3, kolom 'Hoek t.o.v. lengte-as frontwand'.
    hoek_tov_lengte_as_graden: int | NietBeschikbaar | None = None
    # Te vinden in Bijlage 3, kolom 'Lengte uitstekende deel t.o.v. voorzijde frontwand'.
    lengte_uitstekend_deel_cm: int | NietBeschikbaar
    # Te vinden in Bijlage 3, kolom 'Mate van inknijping t.o.v. oorspronkelijke staat'.
    mate_inknijping_cm: int | NietBeschikbaar | None = None
    # Te vinden in Bijlage 3, kolom 'Indrukking van de funderingspaal in de kesp'.
    indrukking_paal_in_kesp: bool | NietBeschikbaar | None = None
    # Te vinden in Bijlage 3, kolom 'Opsluitklos aanwezig?'.
    is_opsluitklos_aanwezig: bool | NietBeschikbaar | None = None
    # Te vinden in Bijlage 3, kolom 'Opsluitklos aantasting'.
    is_opsluitklos_aangetast: bool | NietBeschikbaar
    # Te vinden in Bijlage 3, kolom 'Schades Vervormingen'.
    is_vervormd: bool | NietBeschikbaar | None = None
    # Te vinden in Bijlage 3, kolom 'Schades Aantasting'.
    is_aangetast: bool | NietBeschikbaar | None = None

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> dict[str, list[Kesp]]:
        """Parse crossbeams from a Nomic dataframe, grouped by rakdeel ID."""
        fields = (
            "kesp_nummer",
            "hoogte_cm",
            "breedte_cm",
            "hoek_tov_lengte_as_graden",
            "lengte_uitstekend_deel_cm",
            "mate_inknijping_cm",
            "indrukking_paal_in_kesp",
            "is_opsluitklos_aanwezig",
            "is_opsluitklos_aangetast",
            "is_vervormd",
            "is_aangetast",
            "opmerkingen",
        )
        cls._require_nomic_columns(frame, ("rakdeel_id",) + fields)
        kespen = cls._models_from_nomic_df(frame, fields)
        grouped: dict[str, list[Kesp]] = {}
        for row, kesp in zip(frame.to_dict(orient="records"), kespen):
            rakdeel_id = cls._nomic_text(row["rakdeel_id"])
            grouped.setdefault(rakdeel_id, []).append(kesp)
        return grouped

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path) -> dict[str, list[Kesp]]:
        """Load kespen from the Nomic CSV directory.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV files.

        Returns
        -------
        dict[str, list[Kesp]]
            Kespen grouped by rakdeel ID.
        """
        csv_path = csv_dir / constants.KESP_CSV_FNAME
        return cls.from_nomic_df(read_nomic_csv(csv_path))

    @property
    def identifier(self) -> str:
        """Return a string that uniquely identifies this Kesp instance."""
        return self.kesp_nummer

    @property
    def is_slecht(self) -> bool:
        """Return whether the kesp is considered 'slecht' based on its properties and any associated gebreken."""

        return self.is_aangetast or len(self.gebreken) > 0

    @property
    def kesp_nummer_main(self) -> int | None:
        """Extract the main number from the kesp_nummer, which is expected to be in the format 'Kx'"""
        try:
            return int(self.kesp_nummer.lstrip("K"))
        except:
            logger.warning(f"Failed to extract main nummer from kesp nummer {self.kesp_nummer}")
            return None
