from pydantic import computed_field

from tekstherkenning_ark.models_new.linked import LinkedRecord
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat


class Onderloopsheidscherm(LinkedRecord):
    """Information about an onderloopsheidscherm."""

    is_meerdere_locaties: bool | None | OnverwachtResultaat = None

    @computed_field
    @property
    def is_beschadigd(self) -> bool | None:
        """Return whether there are defects or affected components, or None if not linked to a rak."""
        return self._is_beschadigd("onderbouw/onderloopsheidscherm", "onderloopsheidscherm")
