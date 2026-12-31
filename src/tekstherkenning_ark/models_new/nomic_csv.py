"""Scalar conversion helpers for Nomic dataframe rows."""

import math
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, TypeVar

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar, OnverwachtResultaatType
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat

logger = get_logger(__name__)
TEnum = TypeVar("TEnum", bound=Enum)

# Nomic's "rakdeel_id" column holds the rakdeel's name, not a database identifier.
NOMIC_FIELD_NAMES = {"rakdeel_id": "rakdeel_name"}


def source_values(row: pd.Series) -> dict[str, Any]:
    """Map scalar source columns to field names, replacing pandas missing values with None.

    Parameters
    ----------
    row : pandas.Series
        A Nomic dataframe row.

    Returns
    -------
    dict[str, Any]
        Source values indexed by field name.

    Raises
    ------
    ValueError
        If columns are duplicated or a source value is not scalar.
    """
    if not row.index.is_unique or not row.rename(index=NOMIC_FIELD_NAMES).index.is_unique:
        raise ValueError("Nomic dataframe columns must be unique")
    values = {}
    for key, value in row.items():
        if not isinstance(key, str):
            raise ValueError(f"Nomic column name must be a string: {key!r}")
        if not pd.api.types.is_scalar(value):
            raise ValueError(f"Nomic source value is not scalar for column {key!r}")
        if pd.isna(value):
            value = None
        elif hasattr(value, "item"):
            value = value.item()
        values[NOMIC_FIELD_NAMES.get(key, key)] = value
    return values


def required_rak_id(values: dict[str, Any]) -> str:
    """Return the source row's nonempty rak identifier.

    Parameters
    ----------
    values : dict[str, Any]
        Source row values.

    Returns
    -------
    str
        Identifier of the owning rak.

    Raises
    ------
    ValueError
        If the identifier is missing or empty.
    """
    rak_id = values.get("rak_id")
    if not isinstance(rak_id, str) or not rak_id.strip():
        raise ValueError("A nonempty rak_id is required")
    return rak_id


def unexpected(value: Any, field: str, expected: str, rak_id: str) -> OnverwachtResultaat:
    """Record a source value that cannot be converted.

    Parameters
    ----------
    value : Any
        The original source value.
    field : str
        The source column name.
    expected : str
        The expected value type.
    rak_id : str
        Identifier of the owning rak.

    Returns
    -------
    OnverwachtResultaat
        The preserved value and conversion error.
    """
    details = f"Invalid {expected} for Nomic column {field!r}: {value!r}"
    logger.warning(details)
    return OnverwachtResultaat(
        rak_id=rak_id, waarde=value, onverwacht_resultaat_type=OnverwachtResultaatType.INCORRECT_TYPE, details=details
    )


def text(value: Any) -> str:
    """Convert a scalar source value to text.

    Parameters
    ----------
    value : Any
        A source value.

    Returns
    -------
    str
        Text, or an empty string for a missing value.
    """
    return "" if value is None else str(value)


def number(
    value: Any,
    field: str,
    *,
    rak_id: str,
    integer: bool = True,
    optional: bool = False,
    allow_unavailable: bool = True,
) -> int | float | NietBeschikbaar | OnverwachtResultaat | None:
    """Convert a Nomic number while retaining unavailable or invalid values.

    Parameters
    ----------
    value : Any
        The source value.
    field : str
        The source column name.
    rak_id : str
        Identifier of the owning rak.
    integer : bool, default=True
        Whether the value must be an integer.
    optional : bool, default=False
        Whether an empty value becomes None.
    allow_unavailable : bool, default=True
        Whether unavailable markers are accepted.

    Returns
    -------
    int | float | NietBeschikbaar | OnverwachtResultaat | None
        The converted number or a representation of the source value.
    """
    if isinstance(value, NietBeschikbaar):
        return value if allow_unavailable else unexpected(value, field, "number", rak_id)
    if value is None or (isinstance(value, str) and not value.strip()):
        if optional:
            return None
        return NietBeschikbaar.LEEG if allow_unavailable else unexpected(value, field, "number", rak_id)
    if isinstance(value, str):
        value_text = value.strip()
        try:
            unavailable = NietBeschikbaar(value_text)
        except ValueError:
            pass
        else:
            return unavailable if allow_unavailable else unexpected(value, field, "number", rak_id)
        if value_text.startswith("'-"):
            value_text = value_text[1:]
        value_to_parse = value_text
    else:
        value_to_parse = value
    if isinstance(value_to_parse, bool):
        return unexpected(value, field, "number", rak_id)
    try:
        if integer:
            parsed_integer = Decimal(str(value_to_parse))
            if not parsed_integer.is_finite() or parsed_integer != parsed_integer.to_integral_value():
                return unexpected(value, field, "integer", rak_id)
            return int(parsed_integer)
        parsed = float(value_to_parse)
    except (TypeError, ValueError, OverflowError, InvalidOperation):
        return unexpected(value, field, "number", rak_id)
    if not math.isfinite(parsed):
        return unexpected(value, field, "number", rak_id)
    return parsed


def boolean(
    value: Any, field: str, *, rak_id: str, optional: bool = False, allow_unavailable: bool = True
) -> bool | NietBeschikbaar | OnverwachtResultaat | None:
    """Convert a Nomic boolean, retaining unavailable or invalid values.

    Parameters
    ----------
    value : Any
        The source value.
    field : str
        The source column name.
    rak_id : str
        Identifier of the owning rak.
    optional : bool, default=False
        Whether an empty value becomes None.
    allow_unavailable : bool, default=True
        Whether unavailable markers are accepted.

    Returns
    -------
    bool | NietBeschikbaar | OnverwachtResultaat | None
        The converted boolean or a representation of the source value.
    """
    if isinstance(value, NietBeschikbaar):
        return value if allow_unavailable else unexpected(value, field, "boolean", rak_id)
    if value is None or (isinstance(value, str) and not value.strip()):
        if optional:
            return None
        return NietBeschikbaar.LEEG if allow_unavailable else unexpected(value, field, "boolean", rak_id)
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in {"true", "ja", "yes", "1", "1.0"}:
        return True
    if normalized in {"false", "nee", "no", "0", "0.0"}:
        return False
    if allow_unavailable:
        try:
            return NietBeschikbaar(str(value))
        except ValueError:
            pass
    return unexpected(value, field, "boolean", rak_id)


def enum_value(
    value: Any, field: str, enum_type: type[TEnum], *, rak_id: str, optional: bool = False
) -> TEnum | NietBeschikbaar | OnverwachtResultaat | None:
    """Convert a Nomic enum value, retaining unavailable or invalid values.

    Parameters
    ----------
    value : Any
        The source value.
    field : str
        The source column name.
    enum_type : type[TEnum]
        The expected enum.
    rak_id : str
        Identifier of the owning rak.
    optional : bool, default=False
        Whether an empty value becomes None.

    Returns
    -------
    TEnum | NietBeschikbaar | OnverwachtResultaat | None
        The converted enum or a representation of the source value.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        return None if optional else NietBeschikbaar.LEEG
    try:
        return enum_type(value)
    except ValueError:
        try:
            return NietBeschikbaar(value)
        except ValueError:
            return unexpected(value, field, enum_type.__name__, rak_id)
