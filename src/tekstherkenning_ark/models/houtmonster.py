from __future__ import annotations

from pathlib import Path

import pandas as pd

from tekstherkenning_ark import constants
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv
from tekstherkenning_ark.models.rak_base_model import RakBaseModel


class Houtmonster(RakBaseModel):
    """Houtmonster.

    Attributes:
        codering: Codering van het houtmonster.
        rak_code: Code van het rak waar het houtmonster bij hoort.
        paal_nummer: Nummer van de paal waaruit het houtmonster is genomen.
        houtmonster_code: Code van het houtmonster.
        diameter_paal_ter_hoogte_houtmonster_mm: Diameter van de paal ter hoogte van het houtmonster in millimeters.
        hoogte_onder_nap_cm: Hoogte onder NAP in centimeters.
        hoogte_tov_onderzijde_fundering_cm: Hoogte ten opzichte van onderzijde fundering in centimeters.
        is_wankant_aanwezig: Indicatie of er wankant aanwezig is.
        datum_monstername: Datum waarop het monster is genomen.
        is_aangetast: Indicatie of het hout is aangetast.
        stichtingjaar: Stichtingjaar van het hout.
        gebreken: Inherited from RakBaseModel.
        opmerkingen: Inherited from RakBaseModel.
    """

    # Te vinden in bijlage 1, kolom 'Codering'
    codering: str
    # Te vinden in bijlage 1, kolom "Rak code"
    rak_code: str
    # Te vinden in bijlage 1, kolom "Paal nummer"
    paal_nummer: str
    # Te vinden in bijlage 1, kolom "Houtmonster", of bijlage 2, kolom "Houtmonstercode"
    houtmonster_code: str
    # Te vinden in bijlage 1, kolom "Diameter paal" of bijlage 2, kolom "Diameter paal ter hoogte van houtmonster:"
    diameter_paal_ter_hoogte_houtmonster_mm: int | None = None
    # Te vinden in bijlage 1, kolom "Hoogte t.o.v. NAP" of bijlage 2, kolom "Hoogte monstername onder NAP:"
    hoogte_onder_nap_cm: int | None = None
    # Te vinden in bijlage 1, kolom "Hoogte t.o.v. houtmonster/vloer", of bijlage 2, kolom "Hoogte monstername t.o.v. onderzijde fundering:"
    hoogte_tov_onderzijde_fundering_cm: int | None = None
    # Te vinden in bijlage 1, kolom "Wankant aanwezig?" of bijlage 2, kolom "Wankant aanwezig:"
    is_wankant_aanwezig: bool | None = None
    # Te vinden in bijlage 1, kolom "Datum monstername"
    datum_monstername: str | None = None
    # Te vinden in bijlage 2, kolom "Monster aangetast"
    is_aangetast: bool | None = None
    # Te vinden in bijlage 2, kolom "Stichtingjaar houtmonster:"
    stichtingjaar: int | None = None

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> dict[tuple[str, str], list[Houtmonster]]:
        """Parse wood samples grouped by their rakdeel and pile identifiers."""
        if frame.empty and len(frame.columns) == 0:
            return {}

        fields = (
            "codering",
            "rak_code",
            "paal_nummer",
            "houtmonster_code",
            "diameter_paal_ter_hoogte_houtmonster_mm",
            "hoogte_onder_nap_cm",
            "hoogte_tov_onderzijde_fundering_cm",
            "is_wankant_aanwezig",
            "datum_monstername",
            "is_aangetast",
            "stichtingjaar",
            "opmerkingen",
        )
        cls._require_nomic_columns(frame, ("rakdeel_id",) + fields)
        houtmonsters = cls._models_from_nomic_df(frame, fields)
        grouped: dict[tuple[str, str], list[Houtmonster]] = {}
        for row, houtmonster in zip(frame.to_dict(orient="records"), houtmonsters):
            key = (cls._nomic_text(row["rakdeel_id"]), houtmonster.paal_nummer)
            grouped.setdefault(key, []).append(houtmonster)
        return grouped

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path) -> dict[tuple[str, str], list[Houtmonster]] | None:
        """Load wood samples when their optional Nomic CSV exists.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV files.

        Returns
        -------
        dict[tuple[str, str], list[Houtmonster]] | None
            Wood samples grouped by rakdeel and pile, or ``None`` when the CSV is absent.
        """
        csv_path = csv_dir / constants.HOUTMONSTER_CSV_FNAME
        frame = read_nomic_csv(csv_path, optional=True)
        return cls.from_nomic_df(frame) if frame is not None else None

    @property
    def identifier(self) -> str:
        """Return the codering as unique identifier for this houtmonster."""
        return str(self.codering)

    def __hash__(self):
        return hash(self.codering)
