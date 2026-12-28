from __future__ import annotations

from pathlib import Path

import pandas as pd
from pydantic import BaseModel, ConfigDict

from tekstherkenning_ark.models.nomic_csv import read_nomic_csv


class NomicRecord(BaseModel):
    """A row from an auxiliary Nomic CSV.

    Notes
    -----
    The model allows extra fields to preserve the table's source columns.
    """

    model_config = ConfigDict(extra="allow")

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[NomicRecord]:
        """Create records while preserving every source column.

        Parameters
        ----------
        frame : pandas.DataFrame
            Rows from an auxiliary Nomic CSV.

        Returns
        -------
        list[NomicRecord]
            Records in source row order.
        """
        return [cls(**row) for row in frame.to_dict(orient="records")]

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path, fname: str) -> list[NomicRecord] | None:
        """Load auxiliary records when their optional Nomic CSV exists.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV file.
        fname : str
            Filename of the auxiliary Nomic CSV file.

        Returns
        -------
        list[NomicRecord] | None
            Records in source row order, or ``None`` when the CSV is absent.
        """
        frame = read_nomic_csv(csv_dir / fname, optional=True)
        return cls.from_nomic_df(frame) if frame is not None else None
