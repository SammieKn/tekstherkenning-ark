from pydantic import Field

from tekstherkenning_ark.enums import (
    MateriaalBovenbouw,
    MateriaalFundering,
    MateriaalOnderbouw,
    MateriaalVloer,
    NietBeschikbaar,
)
from tekstherkenning_ark.models_new.base import SourceModel


class RakdeelInfo(SourceModel):
    """Structured information extracted from a Rakdeel description."""

    bouwjaar: int | NietBeschikbaar = Field(
        gt=1600,
        lt=2200,
        default=NietBeschikbaar.LEEG,
        description="Expliciet genoemd bouwjaar van het rakdeel, houd leeg als onbekend.",
    )

    lengte_rakdeel: float | NietBeschikbaar = Field(
        gt=0.0,
        default=NietBeschikbaar.LEEG,
        description="Expliciet genoemde lengte van het rakdeel in meters, houd leeg als onbekend.",
    )

    materiaal_fundering: MateriaalFundering | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Het materiaal van de fundering van het rakdeel. Dit is alles onder de vloer, bijvoorbeeld de palen of damwanden.",
    )

    materiaal_onderbouw: MateriaalOnderbouw | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Het materiaal van de onderbouw van het rakdeel. Dit is alles boven de fundering en onder de kade.",
    )

    materiaal_bovenbouw: MateriaalBovenbouw | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Het materiaal van de bovenbouw van het rakdeel. Dit is het verticale, dragende deel van de bovenbouw.",
    )

    materiaal_vloer: MateriaalVloer | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Het materiaal van de vloer van het rakdeel. Als is aangegeven dat palen erin zijn gestort, dan is het een betonnen vloer.",
    )

    onderloopsheidscherm: bool | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Geef aan of er een onderloopsheidscherm aanwezig is bij dit rakdeel door middel van boolean. Herkenbaar aan woorden zoals 'grondkerend scherm', 'onderloopsheidscherm', 'scherm' in de omschrijving.",
    )

    bovenkant_deksteen_tot_waterlijn_cm: float | NietBeschikbaar = Field(
        gt=0.0,
        default=NietBeschikbaar.LEEG,
        description="Geef de hoogte van de bovenkant van de deksteen ten opzichte van de waterlijn (cm).",
    )

    bovenkant_deksteen_tot_nap_cm: float | NietBeschikbaar = Field(
        gt=0.0,
        default=NietBeschikbaar.LEEG,
        description="Geef de hoogte van de bovenkant van de deksteen ten opzichte van NAP (cm).",
    )

    waterlijn_tot_bovenkant_vloer_cm: float | NietBeschikbaar = Field(
        gt=0.0,
        default=NietBeschikbaar.LEEG,
        description="Geef de afstand onder de waterlijn tot de bovenkant van de vloer in cm.",
    )

    nap_tot_bovenkant_vloer_cm: float | NietBeschikbaar = Field(
        gt=0.0,
        default=NietBeschikbaar.LEEG,
        description="Geef de afstand onder NAP tot de bovenkant van de vloer in cm.",
    )

    onderzijde_constructie_nap_cm: float | NietBeschikbaar = Field(
        gt=0.0,
        default=NietBeschikbaar.LEEG,
        description="Geef de afstand onder NAP tot de onderzijde van de constructie in cm. Te herkennen aan 'onderzijde constructie bevindt zich op x cm onder NAP.'",
    )

    afstand_onderzijde_constructie_tot_bovenkant_vloer_cm: float | NietBeschikbaar = Field(
        gt=0.0,
        default=NietBeschikbaar.LEEG,
        description=(
            "Geef de verticale afstand van de bovenkant van de vloer tot de onderzijde van de constructie in cm. "
            "Tel alleen de genoemde constructiehoogtes tussen deze twee punten op."
        ),
    )
