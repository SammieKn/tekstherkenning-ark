from tekstherkenning_ark.enums import MateriaalBovenbouw, NietBeschikbaar
from tekstherkenning_ark.models_new.base import RakBaseModel
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Bovenbouw(RakBaseModel):
    """Information about a bovenbouw."""

    materiaal: MateriaalBovenbouw | NietBeschikbaar | OnverwachtResultaat = NietBeschikbaar.LEEG
    bovenkant_deksteen_cm_tov_nap: float | None | OnverwachtResultaat = None
