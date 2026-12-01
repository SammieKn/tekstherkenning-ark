from __future__ import annotations

import re
from enum import Enum
from typing import Any

import pandas as pd
from typing_extensions import TYPE_CHECKING

import tekstherkenning_ark.enums as _ark_enums

if TYPE_CHECKING:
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


def _remove_unsafe_values(waarde: Any) -> Any:
    """Converteer enums naar hun waarden en verwijder XML-ongeldige tekens.

    Parameters
    ----------
    waarde : Any
        Waarde uit een Excel-exportcel.

    Returns
    -------
    Any
    De Excel-waarde, met enumwaarden en zonder verboden teksttekens.
    """
    if isinstance(waarde, Enum):
        waarde = waarde.value
    elif isinstance(waarde, str):
        waarde = _ENUM_VALUES_BY_STRING.get(waarde, waarde)
    if isinstance(waarde, str):
        return _ONGELDIGE_XML_TEKENS.sub("", waarde)
    return waarde


def remove_unsafe_values_for_excel(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Converteer enums naar hun waarden en verwijder XML-ongeldige tekens.

    Parameters
    ----------
    dataframe : pd.DataFrame
        DataFrame die naar Excel wordt geëxporteerd.

    Returns
    -------
    pd.DataFrame
        Een opgeschoonde kopie van de DataFrame.
    """
    veilig_dataframe = dataframe.map(_remove_unsafe_values)
    veilig_dataframe.columns = [_remove_unsafe_values(kolom) for kolom in dataframe.columns]
    return veilig_dataframe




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
