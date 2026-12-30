from tekstherkenning_ark.models_new.base import RakBaseModel
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Onderloopsheidscherm(RakBaseModel):
    """Information about an onderloopsheidscherm."""

    is_meerdere_locaties: bool | None | OnverwachtResultaat = None
