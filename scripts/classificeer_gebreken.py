"""Classificeer ruwe gebrekomschrijvingen uit CSV of Excel naar een Excel-export."""

from __future__ import annotations

import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import get_args

import pandas as pd

from tekstherkenning_ark import constants
from tekstherkenning_ark.export_utils import (
    GEBREKEN_TABLE_NAME,
    gebrek_rows_from_source,
    gebreken_dataframes,
    write_excel_dataframes,
)
from tekstherkenning_ark.llm_classifier import GEBREK_PROMPT, _collection_of, extract_list_of_models_from_text
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models.gebrek import Gebrek
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv

logger = get_logger(__name__)


def read_descriptions(input_path: Path, sheet: str | None = None) -> pd.DataFrame:
    """Read raw Nomic descriptions from a CSV file or Excel sheet.

    Parameters
    ----------
    input_path : Path
        CSV or XLSX file with ``codering`` and ``omschrijving`` columns.
    sheet : str | None
        Excel sheet name, or None to read the first sheet.

    Returns
    -------
    pandas.DataFrame
        Source rows with optional metadata columns.
    """
    suffix = input_path.suffix.lower()
    if suffix == ".csv":
        if sheet is not None:
            raise ValueError("--sheet can only be used with an Excel input file.")
        frame = read_nomic_csv(input_path, dtype=str)
    elif suffix == ".xlsx":
        frame = pd.read_excel(
            input_path,
            sheet_name=sheet if sheet is not None else 0,
            keep_default_na=False,
            dtype=object,
        )
    else:
        raise ValueError(f"Unsupported input format {suffix!r}; use a CSV or XLSX file.")

    missing = {"codering", "omschrijving"} - set(frame.columns)
    if missing:
        raise ValueError(f"Input is missing required columns: {', '.join(sorted(missing))}")
    if suffix == ".xlsx":
        frame["codering"] = frame["codering"].map(str)
        frame["omschrijving"] = frame["omschrijving"].map(str)
    return frame


def preserve_source_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Rename source columns that would otherwise be overwritten by output fields.

    Parameters
    ----------
    frame : pandas.DataFrame
        Source descriptions and metadata.

    Returns
    -------
    pandas.DataFrame
        Source data with conflicting columns renamed.
    """
    collection = _collection_of(Gebrek)
    item_union = get_args(collection.model_fields["items"].annotation)[0]
    models = get_args(item_union)
    output_fields = {"gebrek_type"}
    for model in models:
        output_fields.update(model.model_fields)
        output_fields.update(model.model_computed_fields)
    collisions = output_fields.intersection(frame.columns)
    existing_columns = set(frame.columns) | output_fields
    renamed_columns = {}
    for column in sorted(collisions):
        candidate = f"nomic_{column}"
        suffix = 2
        while candidate in existing_columns:
            candidate = f"nomic_{column}_{suffix}"
            suffix += 1
        renamed_columns[column] = candidate
        existing_columns.add(candidate)
        logger.info(f"Renaming source column {column!r} to {candidate!r} to preserve it.")
    return frame.rename(columns=renamed_columns)


def classify_descriptions(frame: pd.DataFrame) -> list[dict[str, object]]:
    """Classify source rows and retain their metadata in the export rows.

    Parameters
    ----------
    frame : pandas.DataFrame
        Raw descriptions with ``codering`` and ``omschrijving`` columns.

    Returns
    -------
    list[dict[str, object]]
        One row per classified defect, or one row without a type for an empty result.
    """
    sources = frame.to_dict(orient="records")
    keys = [(str(source["codering"]), str(source["omschrijving"])) for source in sources]
    unique_keys = list(dict.fromkeys(keys))

    def classify_one(item: tuple[int, tuple[str, str]]) -> list[Gebrek]:
        """Classify one distinct source description."""
        index, (codering, omschrijving) = item
        logger.info(f"Classifying description {index}/{len(unique_keys)}: {codering}")
        return extract_list_of_models_from_text(
            Gebrek, GEBREK_PROMPT, f"Codering: {codering}\nOmschrijving: {omschrijving}"
        )

    with ThreadPoolExecutor(max_workers=constants.MAX_CONCURRENT_THREADS) as executor:
        results = dict(zip(unique_keys, executor.map(classify_one, enumerate(unique_keys, start=1)), strict=True))

    rows = []
    for source, key in zip(sources, keys, strict=True):
        rows.extend(gebrek_rows_from_source(source, results[key]))
    return rows


def export_classifications(input_path: Path, output_path: Path, sheet: str | None = None) -> None:
    """Classify an input file and write the defect sheets to a new Excel workbook.

    Parameters
    ----------
    input_path : Path
        Raw CSV or XLSX file.
    output_path : Path
        New XLSX file to create.
    sheet : str | None
        Optional Excel input sheet name.
    """
    if output_path.suffix.lower() != ".xlsx":
        raise ValueError("The output file must have an .xlsx extension.")
    if output_path.exists():
        raise FileExistsError(f"Output file already exists: {output_path}")
    frame = preserve_source_columns(read_descriptions(input_path, sheet))
    rows = classify_descriptions(frame)
    dataframes = gebreken_dataframes(rows, preserve_newlines=True)
    if not rows:
        dataframes[GEBREKEN_TABLE_NAME] = pd.DataFrame(columns=[*frame.columns, "gebrek_type"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w+b", prefix=f".{output_path.stem}.", suffix=".xlsx", dir=output_path.parent, delete=False
        ) as output_file:
            temporary_path = Path(output_file.name)
            write_excel_dataframes(dataframes, output_file, literal_strings=True)
        # Windows rename rejects existing destinations; POSIX rename would replace them.
        if os.name == "nt":
            os.rename(temporary_path, output_path)
        else:
            os.link(temporary_path, output_path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    logger.info(f"Classified defects exported to {output_path}")


def main() -> None:
    """Parse CLI arguments and classify defect descriptions."""
    parser = argparse.ArgumentParser(description="Classificeer gebrekomschrijvingen uit CSV of Excel.")
    parser.add_argument("input", type=Path, help="Invoerbestand met codering en omschrijving (CSV of XLSX).")
    parser.add_argument(
        "-o", "--output", type=Path, help="Pad voor het nieuwe XLSX-uitvoerbestand (standaard: data/excel_exports)."
    )
    parser.add_argument("--sheet", help="Naam van het Excel-invoerwerkblad (standaard: eerste werkblad).")
    args = parser.parse_args()
    output_path = args.output or constants.DATA_DIR / "excel_exports" / f"{args.input.stem}_geclassificeerd.xlsx"
    export_classifications(args.input, output_path, args.sheet)


if __name__ == "__main__":
    main()
