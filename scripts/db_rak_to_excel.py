"""Export a database-backed flat Rak to a multi-sheet Excel workbook."""

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

import pandas as pd
from pydantic import BaseModel

from tekstherkenning_ark import constants
from tekstherkenning_ark.export_utils import gebreken_dataframes, write_excel_dataframes
from tekstherkenning_ark.models_new import (
    Boorweerstandsmeting,
    Bovenbouw,
    GebrekOmschrijving,
    Houtmonster,
    Kesp,
    Onderbouw,
    Onderloopsheidscherm,
    OnverwachtResultaat,
    Paal,
    Rak,
    Rakdeel,
    RakdeelInfo,
    ToestandOnderdeel,
    Vloer,
)
from tekstherkenning_ark.models_new.gebrek import Gebrek

_COLLECTIONS: tuple[tuple[str, type[BaseModel]], ...] = (
    ("rakdelen", Rakdeel),
    ("rakdeel_infos", RakdeelInfo),
    ("bovenbouwen", Bovenbouw),
    ("onderbouwen", Onderbouw),
    ("vloeren", Vloer),
    ("onderloopsheidschermen", Onderloopsheidscherm),
    ("palen", Paal),
    ("kespen", Kesp),
    ("houtmonsters", Houtmonster),
    ("boorweerstandsmetingen", Boorweerstandsmeting),
    ("gebreksomschrijvingen", GebrekOmschrijving),
    ("toestand_onderdelen", ToestandOnderdeel),
    ("onverwachte_resultaten", OnverwachtResultaat),
)


def _without_descriptions(value: object) -> object:
    """Remove source descriptions from nested defects to keep cells within Excel's text limit."""
    if isinstance(value, list):
        return [_without_descriptions(item) for item in value]
    if isinstance(value, dict):
        return {key: item for key, item in value.items() if key != "gebreksomschrijving"}
    return value


def _row(model: BaseModel, *, exclude: set[str] | None = None) -> dict[str, object]:
    """Convert model fields to Excel cell values, encoding nested data as JSON.

    Parameters
    ----------
    model : BaseModel
        Pydantic record to serialize.
    exclude : set[str] | None, default=None
        Fields exported separately.

    Returns
    -------
    dict[str, object]
        Scalar values and JSON strings for nested values.
    """
    values = model.model_dump(mode="json", exclude=exclude)
    return {
        key: (
            json.dumps(_without_descriptions(value), ensure_ascii=False) if isinstance(value, (dict, list)) else value
        )
        for key, value in values.items()
    }


def _defect_rows(rak: Rak) -> list[dict[str, object]]:
    """Flatten each defect and its linked source description into one row.

    Parameters
    ----------
    rak : Rak
        Rak containing classified defects.

    Returns
    -------
    list[dict[str, object]]
        One row per defect, with prefixed source fields.

    Raises
    ------
    ValueError
        If an extra field would overwrite another exported field.
    """
    rows = []
    for defect in rak.gebreken:
        values = _row(defect, exclude={"gebreksomschrijving"})
        row = {"gebrek_type": values.pop("gebrek_type"), **values}
        if defect.gebreksomschrijving is not None:
            for name, value in _row(defect.gebreksomschrijving).items():
                column = f"gebreksomschrijving_{name}"
                if column in row:
                    raise ValueError(f"Defect source field conflicts with exported column {column!r}")
                row[column] = value
        rows.append(row)
    return rows


def _unexpected_result_rows(rak: Rak) -> list[dict[str, object]]:
    """Include standalone results and errors attached to individual model fields.

    Parameters
    ----------
    rak : Rak
        Rak whose fields and standalone results are exported.

    Returns
    -------
    list[dict[str, object]]
        Error rows, including worksheet, row, and field for attached results.
    """
    rows = [_row(error) for error in rak.onverwachte_resultaten]
    collections: list[tuple[str, Sequence[BaseModel]]] = [("rakken", [rak])]
    collections.extend((name, getattr(rak, name)) for name, _ in _COLLECTIONS if name != "onverwachte_resultaten")
    collections.append(("gebreken", rak.gebreken))
    described = {id(description) for description in rak.gebreksomschrijvingen}

    def add_field_errors(record: BaseModel, sheet: str, row_number: int, prefix: str = "") -> None:
        """Append field errors with a location in the exported workbook."""
        for name in [*type(record).model_fields, *type(record).model_computed_fields, *(record.model_extra or {})]:
            value = getattr(record, name)
            if not isinstance(value, OnverwachtResultaat):
                continue
            result = _row(value)
            location = {"record_tabel": sheet, "record_rij": row_number, "record_veld": f"{prefix}{name}"}
            if location.keys() & result.keys():
                raise ValueError("Unexpected result has fields reserved for its export location")
            rows.append({**result, **location})

    for sheet, records in collections:
        for row_number, record in enumerate(records, start=2):
            add_field_errors(record, sheet, row_number)
            if isinstance(record, Gebrek) and record.gebreksomschrijving is not None:
                description = record.gebreksomschrijving
                if id(description) not in described:
                    add_field_errors(description, sheet, row_number, "gebreksomschrijving_")
                    described.add(id(description))
    return rows


def export_rak_to_excel(rak: Rak, output_dir: Path) -> Path:
    """Write a flat Rak's collections to a new Excel workbook.

    Parameters
    ----------
    rak : Rak
        Rak loaded from the database.
    output_dir : Path
        Directory for the workbook.

    Returns
    -------
    Path
        Path to the generated workbook.

    Raises
    ------
    ValueError
        If the rak name cannot be used as a filename.
    FileExistsError
        If the output workbook already exists.
    """
    if (
        not isinstance(rak.raknaam, str)
        or not rak.raknaam.strip()
        or rak.raknaam in {".", ".."}
        or "/" in rak.raknaam
        or "\\" in rak.raknaam
    ):
        raise ValueError("The raknaam must be a nonempty filename without path separators")
    output_path = output_dir / f"{rak.raknaam}.xlsx"
    if output_path.exists():
        raise FileExistsError(f"Output file already exists: {output_path}")

    rak.link_records()
    collection_names = {name for name, _ in _COLLECTIONS} | {"gebreken"}
    frames = {"rakken": pd.DataFrame([_row(rak, exclude=collection_names)])}
    for name, model_type in _COLLECTIONS:
        excluded = {"rakdeel"} if model_type is RakdeelInfo else set()
        rows = (
            _unexpected_result_rows(rak)
            if name == "onverwachte_resultaten"
            else [_row(record, exclude=excluded) for record in getattr(rak, name)]
        )
        frames[name] = (
            pd.DataFrame(rows)
            if rows
            else pd.DataFrame(
                columns=[
                    field
                    for field in [*model_type.model_fields, *model_type.model_computed_fields]
                    if field not in excluded
                ]
            )
        )

    defect_rows = _defect_rows(rak)
    defect_frames = gebreken_dataframes(defect_rows, preserve_newlines=True)
    if not defect_rows:
        fields = [name for name in Gebrek.model_fields if name != "gebreksomschrijving"]
        defect_frames["gebreken"] = pd.DataFrame(columns=["gebrek_type", *fields])
    frames.update(defect_frames)
    output_dir.mkdir(parents=True, exist_ok=True)
    write_excel_dataframes(frames, output_path, literal_strings=True)
    return output_path


def main() -> None:
    """Load one rak from the configured database and export it to Excel."""
    parser = argparse.ArgumentParser(description="Exporteer een rak uit de database naar Excel.")
    parser.add_argument("raknaam", help="Naam van de rak in de database.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=constants.NOMIC_DIR / "processed",
        help="Uitvoermap voor Excel (standaard: data/nomic/processed).",
    )
    args = parser.parse_args()
    rak = Rak.from_db(args.raknaam)
    output_path = export_rak_to_excel(rak, args.output_dir)
    print(f"Excel opgeslagen: {output_path}")


if __name__ == "__main__":
    main()
