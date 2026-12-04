from pathlib import Path
from typing import Annotated, Self

import pandas as pd
from pydantic import BaseModel, Field, computed_field

from tekstherkenning_ark import constants
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models.gebrek import (
    BuikInWand,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    OnbekendGebrek,
    OnderloopsheidschermBeschadigd,
    Scheefstand,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
    VloerBeschadigd,
)
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv
from tekstherkenning_ark.utils import get_kesp_id, get_paal_id

# Keep this union aligned with all concrete Gebrek subclasses; the `kind`
# discriminator prevents overlapping field sets from selecting the wrong subtype.
GebrekVariant = Annotated[
    Scheur
    | ScheurMetselwerk
    | ScheurHout
    | GrondVoerendGat
    | BuikInWand
    | Scheefstand
    | LokaalVerdwenenMetselwerk
    | OnderloopsheidschermBeschadigd
    | VloerBeschadigd
    | OnbekendGebrek,
    Field(discriminator="kind"),
]


class GebrekOmschrijving(BaseModel, extra="allow"):
    """Model voor de omschrijving van een gebrek, ontrokken uit de gebrekentabel.

    Attributes
    ----------
    codering : str
        Codering van het gebrek.
    omschrijving : str
        Omschrijving van het gebrek.
    figuurnummer : str | NietBeschikbaar
        Figuurnummer behorend bij het gebrek.
    extracted_gebreken : list[GebrekVariant] | None
        Geclassificeerde gebreken uit de omschrijving, of None zolang deze nog niet is geclassificeerd.

    Properties (berekend)
    ---------------------
    gebrek_type : str
        Het type gebrek (klassenaam van het gebrek).
    """

    codering: str
    omschrijving: str
    figuurnummer: str | NietBeschikbaar
    extracted_gebreken: list[GebrekVariant] | None = None

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> dict[tuple[str, str, str], list[Self]]:
        """Create source descriptions grouped by rakdeel, model path, and component ID.

        Parameters
        ----------
        frame : pandas.DataFrame
            Rows from ``gebreken.csv``.

        Returns
        -------
        dict[tuple[str, str, str], list[GebrekOmschrijving]]
            Source descriptions keyed by ``(rakdeel_id, model_pad, component_id)``.
        """
        columns = ("rakdeel_id", "model_pad", "codering", "omschrijving", "figuurnummer")
        missing_columns = set(columns) - set(frame.columns)
        if missing_columns:
            raise ValueError(f"gebreken.csv is missing required columns: {', '.join(sorted(missing_columns))}")

        def value_as_text(value: object) -> str:
            return "" if value is None or pd.isna(value) else str(value)

        grouped: dict[tuple[str, str, str], list[Self]] = {}

        for row in frame.to_dict(orient="records"):
            codering = value_as_text(row["codering"])
            model_pad = value_as_text(row["model_pad"]).strip().lower().strip("/")
            component_id = ""
            if model_pad == "onderbouw/palen":
                component_id = get_paal_id(codering) or ""
            elif model_pad == "onderbouw/kespen":
                component_id = get_kesp_id(codering) or ""
            values = {
                "codering": codering,
                "omschrijving": value_as_text(row["omschrijving"]),
                "figuurnummer": value_as_text(row["figuurnummer"]),
            }
            known_fields = set(cls.model_fields) | set(cls.model_computed_fields)
            values.update({key: value for key, value in row.items() if key not in known_fields})
            if "gebrek_type" in row:
                values["nomic_gebrek_type"] = row["gebrek_type"]
            gebrek = cls(**values)
            key = (value_as_text(row["rakdeel_id"]).strip(), model_pad, component_id)
            grouped.setdefault(key, []).append(gebrek)
        return grouped

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path) -> dict[tuple[str, str, str], list[Self]]:
        """Load defect descriptions from the Nomic CSV directory.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV files.

        Returns
        -------
        dict[tuple[str, str, str], list[Self]]
            Defect descriptions grouped by rakdeel, model path, and component ID.
        """
        csv_path = csv_dir / constants.GEBREK_OMSCHRIJVING_CSV_FNAME
        return cls.from_nomic_df(read_nomic_csv(csv_path))
