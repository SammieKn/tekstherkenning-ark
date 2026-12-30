from tekstherkenning_ark.enums import MateriaalVloer, NietBeschikbaar
from tekstherkenning_ark.models_new.base import RakBaseModel
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Vloer(RakBaseModel):
    """Information about a vloer."""

    materiaal: MateriaalVloer | NietBeschikbaar | OnverwachtResultaat
    bovenkant_vloer_cm_tov_nap: float | None | OnverwachtResultaat = None
    is_meerdere_locaties: bool | None | OnverwachtResultaat = None
