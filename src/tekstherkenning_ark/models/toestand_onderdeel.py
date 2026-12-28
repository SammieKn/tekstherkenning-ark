from __future__ import annotations

from pathlib import Path

import pandas as pd
from pydantic import BaseModel, ConfigDict, model_validator

from tekstherkenning_ark import constants, utils
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv
from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaat

logger = get_logger(__name__)


class ToestandOnderdeel(BaseModel):
    model_config = ConfigDict(extra="allow")

    constructie_onderdeel: str
    aangetast: bool | NietBeschikbaar | OnverwachtResultaat

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> dict[str, list[ToestandOnderdeel]]:
        """Create condition records grouped by rakdeel ID.

        Parameters
        ----------
        frame : pandas.DataFrame
            Rows from ``toestandsbepalingen.csv``.

        Returns
        -------
        dict[str, list[ToestandOnderdeel]]
            Condition records keyed by rakdeel ID.
        """
        columns = ("rakdeel_id", "onderdeel", "aangetast")
        missing_columns = set(columns) - set(frame.columns)
        if missing_columns:
            raise ValueError(
                f"toestandsbepalingen.csv is missing required columns: {', '.join(sorted(missing_columns))}"
            )

        grouped: dict[str, list[ToestandOnderdeel]] = {}
        for row in frame.to_dict(orient="records"):
            aangetast = row["aangetast"]
            if isinstance(aangetast, str):
                normalized = aangetast.strip().lower()
                if normalized in {"true", "ja", "yes", "1"}:
                    aangetast = True
                elif normalized in {"false", "nee", "no", "0"}:
                    aangetast = False
                elif not normalized:
                    aangetast = NietBeschikbaar.LEEG
                else:
                    aangetast = utils.parse_ja_nee(aangetast)
            elif pd.isna(aangetast):
                aangetast = NietBeschikbaar.LEEG
            elif isinstance(aangetast, (int, float)):
                aangetast = bool(aangetast)
            onderdeel = "" if pd.isna(row["onderdeel"]) else str(row["onderdeel"]).strip()
            toestand = cls(
                constructie_onderdeel=onderdeel,
                aangetast=aangetast,
                **{key: value for key, value in row.items() if key not in cls.model_fields},
            )
            rakdeel_id = "" if pd.isna(row["rakdeel_id"]) else str(row["rakdeel_id"]).strip()
            grouped.setdefault(rakdeel_id, []).append(toestand)
        return grouped

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path) -> dict[str, list[ToestandOnderdeel]]:
        """Load condition records from the Nomic CSV directory.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV files.

        Returns
        -------
        dict[str, list[ToestandOnderdeel]]
            Condition records grouped by rakdeel ID.
        """
        csv_path = csv_dir / constants.TOESTAND_ONDERDEEL_CSV_FNAME
        return cls.from_nomic_df(read_nomic_csv(csv_path))

    @model_validator(mode="after")
    def validate_single_classification(self) -> ToestandOnderdeel:
        """Validate that only one classification applies to this constructie_onderdeel."""

        classifications = []
        if self.is_vloer():
            classifications.append("vloer")
        if self.is_onderbouw():
            classifications.append("onderbouw")
        if self.is_bovenbouw():
            classifications.append("bovenbouw")
        if self.is_onderloopsheidscherm():
            classifications.append("onderloopsheidscherm")

        if len(classifications) > 1:
            logger.warning(
                f"Constructie onderdeel '{self.constructie_onderdeel}' heeft meerdere classificaties: {', '.join(classifications)}"
            )

        return self

    def is_vloer(self) -> bool:
        """Check if this ToestandOnderdeel is classified as a 'vloer' based on its constructie_onderdeel."""

        return any(patroon in self.constructie_onderdeel for patroon in constants.CONSTRUCTIE_ONDERDELEN_VLOER)

    def is_onderbouw(self) -> bool:
        """Check if this ToestandOnderdeel is classified as 'onderbouw' based on its constructie_onderdeel."""

        return any(patroon in self.constructie_onderdeel for patroon in constants.CONSTRUCTIE_ONDERDELEN_ONDERBOUW)

    def is_bovenbouw(self) -> bool:
        """Check if this ToestandOnderdeel is classified as 'bovenbouw' based on its constructie_onderdeel."""

        return any(patroon in self.constructie_onderdeel for patroon in constants.CONSTRUCTIE_ONDERDELEN_BOVENBOUW)

    def is_onderloopsheidscherm(self) -> bool:
        """Check if this ToestandOnderdeel is classified as 'onderloopsheidscherm' based on its constructie_onderdeel."""

        return any(
            patroon in self.constructie_onderdeel for patroon in constants.CONSTRUCTIE_ONDERDELEN_ONDERLOOPSHEIDSCHERM
        )
