from typing import Any

from tekstherkenning_ark.enums import OnverwachtResultaatType
from tekstherkenning_ark.models_new.source import SourceModel


class OnverwachtResultaat(SourceModel):
    """An unexpected value encountered during processing."""

    waarde: Any
    onverwacht_resultaat_type: OnverwachtResultaatType = OnverwachtResultaatType.ONBEKEND
    details: str = ""
    model_pad: str | None = None
