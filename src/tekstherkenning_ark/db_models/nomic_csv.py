"""Scalar conversion helpers for Nomic CSV rows."""

from __future__ import annotations

import json
from enum import Enum
from typing import Any, TypeVar

import pandas as pd

from tekstherkenning_ark.enums import NietBeschikbaar

TEnum = TypeVar("TEnum", bound=Enum)


def text(value: Any) -> str:
    """Convert a CSV value to text, using an empty string for missing values."""
    if pd.isna(value):
        return ""
    return str(value)


def number(
    value: Any, *, integer: bool = True, optional: bool = False, allow_unavailable: bool = True
) -> int | float | NietBeschikbaar | None:
    """Convert a numeric CSV value, rejecting invalid or fractional integers."""
    if pd.isna(value) or (isinstance(value, str) and not value.strip()):
        if optional:
            return None
        if allow_unavailable:
            return NietBeschikbaar.LEEG
        raise ValueError(f"Missing numeric value: {value!r}")
    if isinstance(value, str):
        try:
            unavailable = NietBeschikbaar(value)
        except ValueError:
            pass
        else:
            if not allow_unavailable:
                raise ValueError(f"Invalid numeric value: {value!r}")
            return unavailable
    if isinstance(value, bool):
        raise ValueError(f"Invalid numeric value: {value!r}")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid numeric value: {value!r}") from error
    if not pd.notna(numeric) or numeric in (float("inf"), float("-inf")):
        raise ValueError(f"Invalid numeric value: {value!r}")
    if integer:
        if not numeric.is_integer():
            raise ValueError(f"Invalid integer value: {value!r}")
        return int(numeric)
    return numeric


def boolean(value: Any, *, optional: bool = False, allow_unavailable: bool = True) -> bool | NietBeschikbaar | None:
    """Convert a Nomic boolean, retaining unavailable markers."""
    if pd.isna(value) or (isinstance(value, str) and not value.strip()):
        return None if optional else NietBeschikbaar.LEEG
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in {"true", "ja", "yes", "1", "1.0"}:
        return True
    if normalized in {"false", "nee", "no", "0", "0.0"}:
        return False
    if not allow_unavailable:
        raise ValueError(f"Invalid boolean value: {value!r}")
    try:
        return NietBeschikbaar(str(value))
    except ValueError as error:
        raise ValueError(f"Invalid boolean value: {value!r}") from error


def enum_value(
    value: Any, enum_type: type[TEnum], *, optional: bool = False, allow_unavailable: bool = True
) -> TEnum | NietBeschikbaar | None:
    """Convert an enum or unavailable value from a CSV."""
    if pd.isna(value) or (isinstance(value, str) and not value.strip()):
        return None if optional else NietBeschikbaar.LEEG
    try:
        return enum_type(value)
    except ValueError:
        if not allow_unavailable:
            raise ValueError(f"Invalid {enum_type.__name__} value: {value!r}")
        try:
            return NietBeschikbaar(value)
        except ValueError as error:
            raise ValueError(f"Invalid {enum_type.__name__} value: {value!r}") from error


def extra_data(row: pd.Series, fields: tuple[str, ...]) -> dict[str, Any]:
    """Retain unmapped scalar CSV columns in a JSON-compatible dictionary."""
    if not row.index.is_unique:
        raise ValueError("Nomic dataframe columns must be unique")
    result = {}
    for key, value in row.items():
        if key in fields:
            continue
        if not pd.api.types.is_scalar(value):
            raise ValueError(f"Nomic source value is not a scalar: {value!r}")
        if pd.isna(value):
            value = None
        elif hasattr(value, "item"):
            value = value.item()
        try:
            json.dumps(value, allow_nan=False)
        except (TypeError, ValueError) as error:
            raise ValueError(f"Nomic source value is not JSON-compatible: {value!r}") from error
        result[key] = value
    return result
