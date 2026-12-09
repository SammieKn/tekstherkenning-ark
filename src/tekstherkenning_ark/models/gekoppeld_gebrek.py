from pydantic import BaseModel

from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving, GebrekVariant


class GekoppeldGebrek(BaseModel):
    """A classified defect with a reference to its original source description.

    Attributes
    ----------
    omschrijving : GebrekOmschrijving
        Shared source description owned by the rakdeel.
    gebrek : GebrekVariant
        Individual classified defect assigned to a structural element.
    """

    omschrijving: GebrekOmschrijving
    gebrek: GebrekVariant
