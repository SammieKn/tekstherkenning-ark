from tekstherkenning_ark.enums import MateriaalFundering, MateriaalOnderbouw, NietBeschikbaar
from tekstherkenning_ark.models_new.base import RakBaseModel
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Onderbouw(RakBaseModel):
    """Information about an onderbouw."""

    materiaal: MateriaalOnderbouw | NietBeschikbaar | OnverwachtResultaat = NietBeschikbaar.LEEG
    materiaal_fundering: MateriaalFundering | NietBeschikbaar | OnverwachtResultaat = NietBeschikbaar.LEEG
