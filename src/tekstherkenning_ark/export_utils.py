from __future__ import annotations

import re
from enum import Enum
from pathlib import Path
from typing import Any, BinaryIO

import pandas as pd
from typing_extensions import TYPE_CHECKING

import tekstherkenning_ark.enums as _ark_enums

if TYPE_CHECKING:
    from tekstherkenning_ark.models.gebrek import Gebrek
    from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaat

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.logger import get_logger

logger = get_logger(__name__)

_ONGELDIGE_XML_TEKENS = re.compile(r"[\x00-\x08\x0B\x0C\x0E-\x1F\uD800-\uDFFF\uFFFE\uFFFF]")
_ENUM_VALUES_BY_STRING = {
    str(member): member.value
    for enum_type in vars(_ark_enums).values()
    if isinstance(enum_type, type) and issubclass(enum_type, Enum) and enum_type.__module__ == _ark_enums.__name__
    for member in enum_type
}

RAK_TABLE_NAME = "rakken"
RAKDEEL_TABLE_NAME = "rakdelen"
BOVENBOUW_TABLE_NAME = "bovenbouw"
ONDERBOUW_TABLE_NAME = "onderbouw"
HOUTMONSTER_TABLE_NAME = "houtmonsters"
BOORWEERSTANDSMETINGEN_TABLE_NAME = "boorweerstandsmetingen"
NOMIC_DOCUMENT_TABLE_NAME = "document"
NOMIC_SAMENVATTING_TABLE_NAME = "samenvatting"
NOMIC_WIJZIGINGEN_TABLE_NAME = "wijzigingen"
PALEN_TABLE_NAME = "palen"
KESPEN_TABLE_NAME = "kespen"
GEBREKEN_TABLE_NAME = "gebreken"
TOESTANDBEPALINGEN_TABLE_NAME = "toestandsbepalingen"
ONVERWACHT_RESULTATEN_TABLE_NAME = "onverwachte_resultaten"


def remove_collection_fields(data: dict[str, Any]) -> dict[str, Any]:
    """Verwijder alle velden uit een dictionary waarvan de waarde een list is of een dict instance.

    Dit is nodig voor Excel export omdat geneste lijsten en geneste objecten niet goed
    geserialiseerd kunnen worden naar Excel.

    Parameters
    ----------
    data : dict[str, Any]
        Dictionary met mogelijk list-waarden of dict instances

    Returns
    -------
    dict[str, Any]
        Dictionary zonder list-waarden en dict instances
    """

    cleaned_data = {key: value for key, value in data.items() if not isinstance(value, (list, dict))}
    return cleaned_data


def _remove_unsafe_values(waarde: Any, *, normalize_enum_strings: bool = True) -> Any:
    """Converteer enums naar hun waarden en verwijder XML-ongeldige tekens.

    Parameters
    ----------
    waarde : Any
        Waarde uit een Excel-exportcel.
    normalize_enum_strings : bool, default=True
        Of tekst met een enumnaam naar de enumwaarde wordt omgezet.

    Returns
    -------
    Any
    De Excel-waarde, met enumwaarden en zonder verboden teksttekens.
    """
    if isinstance(waarde, Enum):
        waarde = waarde.value
    elif normalize_enum_strings and isinstance(waarde, str):
        waarde = _ENUM_VALUES_BY_STRING.get(waarde, waarde)
    if isinstance(waarde, str):
        return _ONGELDIGE_XML_TEKENS.sub("", waarde)
    return waarde


def remove_unsafe_values_for_excel(dataframe: pd.DataFrame, *, normalize_enum_strings: bool = True) -> pd.DataFrame:
    """Converteer enums naar hun waarden en verwijder XML-ongeldige tekens.

    Parameters
    ----------
    dataframe : pd.DataFrame
        DataFrame die naar Excel wordt geëxporteerd.
    normalize_enum_strings : bool, default=True
        Of tekst met een enumnaam naar de enumwaarde wordt omgezet.

    Returns
    -------
    pd.DataFrame
        Een opgeschoonde kopie van de DataFrame.
    """
    veilig_dataframe = dataframe.map(
        lambda value: _remove_unsafe_values(value, normalize_enum_strings=normalize_enum_strings)
    )
    veilig_dataframe.columns = [
        _remove_unsafe_values(kolom, normalize_enum_strings=normalize_enum_strings) for kolom in dataframe.columns
    ]
    return veilig_dataframe


def gebrek_rows_from_source(source: dict[str, Any], defects: list[Gebrek]) -> list[dict[str, Any]]:
    """Create one export row per defect, retaining a row for an empty classification.

    Parameters
    ----------
    source : dict[str, Any]
        Source description and metadata.
    defects : list[Gebrek]
        Defects classified from the source.

    Returns
    -------
    list[dict[str, Any]]
        Export rows with source fields and classified defect fields.
    """
    rows = []
    for defect in defects or [None]:
        fields = defect.model_dump(mode="python") if defect is not None else {}
        fields.pop("gebrek_type", None)
        rows.append({**source, "gebrek_type": type(defect).__name__ if defect is not None else None, **fields})
    return rows


def gebreken_dataframes(rows: list[dict[str, Any]], *, preserve_newlines: bool = False) -> dict[str, pd.DataFrame]:
    """Create the combined defect sheet and sheets for each classified type.

    Parameters
    ----------
    rows : list[dict[str, Any]]
        Classified defect rows.
    preserve_newlines : bool, default=False
        Whether to retain line breaks in exported values.

    Returns
    -------
    dict[str, pandas.DataFrame]
        Dataframes keyed by their worksheet names.
    """
    rows_by_type: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        gebrek_type = row["gebrek_type"]
        if isinstance(gebrek_type, str):
            rows_by_type.setdefault(gebrek_type, []).append(
                {field: value for field, value in row.items() if field != "gebrek_type"}
            )
    dataframes = {GEBREKEN_TABLE_NAME: pd.DataFrame(rows)}
    dataframes.update(
        {
            f"{GEBREKEN_TABLE_NAME}_{gebrek_type}": pd.DataFrame(type_rows)
            for gebrek_type, type_rows in rows_by_type.items()
        }
    )
    if not preserve_newlines:
        dataframes = {name: dataframe.replace("\n", " ", regex=True) for name, dataframe in dataframes.items()}
    return dataframes


def write_excel_dataframes(
    dataframes: dict[str, pd.DataFrame], excel_path: Path | BinaryIO, *, literal_strings: bool = False
) -> None:
    """Write sanitized dataframes using the project's Excel sheet and width conventions.

    Parameters
    ----------
    dataframes : dict[str, pandas.DataFrame]
        Dataframes keyed by their worksheet names.
    excel_path : Path | BinaryIO
        Output path or open binary file.
    literal_strings : bool, default=False
        Preserve text values and write formula-like strings as literal cells.
    """
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for name, dataframe in dataframes.items():
            logger.info(f"Exporting {len(dataframe)} rows from {name} to Excel sheet")
            dataframe = remove_unsafe_values_for_excel(dataframe, normalize_enum_strings=not literal_strings)
            sheet_name = name[:30]
            dataframe.to_excel(writer, sheet_name=sheet_name, index=False)
            worksheet = writer.sheets[sheet_name]
            for column in worksheet.columns:
                if literal_strings:
                    for cell in column:
                        if cell.data_type == "f":
                            cell.data_type = "s"
                max_length = max((len(str(cell.value)) for cell in column if cell.value), default=0)
                worksheet.column_dimensions[column[0].column_letter].width = min(max_length + 2, 50)


def remove_onverwacht_resultaat_from_table_rows(
    table_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Replace any OnverwachtResultaat values in the table rows with their waarde, and log how many were found."""

    from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaat

    n_onverwacht = 0

    for row in table_rows:
        for key, value in row.items():
            if isinstance(value, OnverwachtResultaat):
                n_onverwacht += 1
                row[key] = value.waarde

    logger.info(f"{n_onverwacht} onverwachte resultaten gevonden en omgezet naar hun waarde in de tabel.")

    return table_rows


def waarde_naar_excel(waarde: bool | NietBeschikbaar | OnverwachtResultaat):
    """Converteer toestandwaarde naar een Excel-vriendelijk type."""
    if isinstance(waarde, bool):
        return waarde

    if hasattr(waarde, "model_dump"):
        try:
            return waarde.model_dump()
        except Exception:
            return str(waarde)

    if hasattr(waarde, "value"):
        return waarde.value

    return str(waarde)


def haal_rakdeel_id_en_model_pad(pad: str) -> tuple[str, str]:
    """Haal `rakdeel_id` en `model_pad` uit hiërarchisch pad."""
    delen = [deel for deel in pad.split("/") if deel]
    if len(delen) < 2:
        return "", ""

    rakdeel_id = delen[1]
    model_pad = "/".join(delen[2:]) if len(delen) > 2 else "rakdeel"
    return rakdeel_id, model_pad
