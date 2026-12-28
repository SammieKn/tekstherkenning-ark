from __future__ import annotations

from pathlib import Path
from typing import Literal, overload

import pandas as pd

from tekstherkenning_ark.logger import get_logger

logger = get_logger(__name__)


@overload
def read_nomic_csv(
    csv_path: Path, *, optional: Literal[False] = False, dtype: type | dict[str, type] | None = None
) -> pd.DataFrame: ...


@overload
def read_nomic_csv(
    csv_path: Path, *, optional: Literal[True], dtype: type | dict[str, type] | None = None
) -> pd.DataFrame | None: ...


def read_nomic_csv(
    csv_path: Path, *, optional: bool = False, dtype: type | dict[str, type] | None = None
) -> pd.DataFrame | None:
    """Read one Nomic CSV file.

    Parameters
    ----------
    csv_path : Path
        Path to the CSV file.
    optional : bool, default=False
        Whether a missing file should return ``None`` instead of raising.
    dtype : type | dict[str, type] | None
        Optional type for every column or types for selected columns.

    Returns
    -------
    pandas.DataFrame | None
        The CSV contents, or ``None`` when an optional file is missing.

    Raises
    ------
    FileNotFoundError
        If a required file does not exist.
    """
    if not csv_path.is_file():
        if optional:
            return None
        raise FileNotFoundError(f"Required Nomic CSV file not found: {csv_path}")

    logger.info(f"Reading {csv_path}")
    return pd.read_csv(csv_path, sep=None, engine="python", keep_default_na=False, dtype=dtype)
