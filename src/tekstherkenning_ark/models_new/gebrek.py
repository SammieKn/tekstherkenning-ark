from typing import Annotated, Literal

from pydantic import Field, computed_field

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.base import BeschikbareTekst, SourceModel
from tekstherkenning_ark.models_new.gebrek_omschrijving import GebrekOmschrijving


def _start(start: object, eind: object, lengte: object) -> float | NietBeschikbaar:
    """Return the filled-in start, or derive it from the end and length."""
    if isinstance(start, float):
        return start
    if isinstance(eind, float) and isinstance(lengte, float):
        return eind - lengte
    return NietBeschikbaar.LEEG


def _eind(start: object, eind: object, lengte: object) -> float | NietBeschikbaar:
    """Return the filled-in end, or derive it from the start and length."""
    if isinstance(eind, float):
        return eind
    if isinstance(start, float) and isinstance(lengte, float):
        return start + lengte
    return NietBeschikbaar.LEEG


def _lengte(start: object, eind: object, lengte: object) -> float | NietBeschikbaar:
    """Return the filled-in length, or derive it from the start and end."""
    if isinstance(lengte, float):
        return lengte
    if isinstance(start, float) and isinstance(eind, float):
        return eind - start
    return NietBeschikbaar.LEEG


class Gebrek(SourceModel):
    """Model voor een gebrek."""

    model_pad: str | None = None
    codering: str | None = None
    gebreksomschrijving: GebrekOmschrijving | None = None

    @computed_field
    @property
    def gebrek_type(self) -> str:
        """Return the concrete defect type."""
        return type(self).__name__


class Scheur(Gebrek):
    """Een scheur, barst of spleet."""

    kind: Literal["Scheur"] = Field(default="Scheur", description="Het concrete gebrekstype.")

    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "Afstand van het startrak in meters. Zoek naar 'op X meter vanaf start rak' of 'vanaf startrak'. "
            "Als een object zoals een brug als referentie wordt genoemd, gebruik dat als startrak."
        ),
    )

    start_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van het beginobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld P1.12.",
    )

    eind_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "ID van het eindobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld K2.3. "
            "Vul dit veld ook in als slechts één object-ID wordt genoemd en dit expliciet het eindpunt is."
        ),
    )

    lengte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "Lengte van de scheur in centimeters. De maat kan als lengte of hoogte zijn beschreven; "
            "koppel de juiste dimensie aan de scheur, niet aan de locatie ervan."
        ),
    )

    scheurwijdte_mm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Maximale scheurwijdte in millimeters, vaak aangeduid als 'SW' of 'scheurwijdte'.",
    )


class ScheurMetselwerk(Scheur):
    """Een scheur in de metselwerkwand van de bovenbouw van een kademuur."""

    kind: Literal["ScheurMetselwerk"] = Field(default="ScheurMetselwerk", description="Het concrete gebrekstype.")

    afstand_van_waterlijn_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van de scheur tot de waterlijn in centimeters. Zoek naar 'waterlijn' of 'WL'.",
    )

    afstand_van_deksloof_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van de scheur tot de deksloof in centimeters.",
    )

    is_inprikbaar: bool | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Of de scheur inprikbaar is. Zoek naar 'inprikbaar' of een expliciete ontkenning daarvan.",
    )

    orientatie: Literal["verticaal", "horizontaal", "diagonaal"] | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Oriëntatie van de scheur: verticaal, horizontaal of diagonaal.",
    )


class ScheurHout(Scheur):
    """Een scheur in een houten paal of kesp van een kademuur."""

    kind: Literal["ScheurHout"] = Field(default="ScheurHout", description="Het concrete gebrekstype.")

    diepte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Diepte van de scheur in centimeters.",
    )

    orientatie: Literal["verticaal", "horizontaal"] | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Oriëntatie van de scheur: verticaal of horizontaal.",
    )


class GrondVoerendGat(Gebrek):
    """Een gat in de bovenbouw van een kademuur waar grond doorheen kan stromen.

    De bovenbouw ligt boven de vloer en omvat bijvoorbeeld de metselwerk- of betonnen wand.
    De vloer en het onderloopsheidscherm behoren niet tot de bovenbouw.
    """

    kind: Literal["GrondVoerendGat"] = Field(default="GrondVoerendGat", description="Het concrete gebrekstype.")

    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters. Zoek naar 'vanaf start rak' of een afstand in meters.",
    )

    start_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van het beginobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld P1.12.",
    )

    eind_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "ID van het eindobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld K2.3. "
            "Vul dit veld ook in als slechts één object-ID wordt genoemd en dit expliciet het eindpunt is."
        ),
    )

    breedte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Breedte van het gat in centimeters; kan als 'breedte', 'b' of eerste maat in B x H x D staan.",
    )

    hoogte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Hoogte van het gat in centimeters; kan als 'hoogte', 'h' of tweede maat in B x H x D staan.",
    )

    diepte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Diepte van het gat in centimeters; kan als 'diepte', 'd' of derde maat in B x H x D staan.",
    )


class BuikInWand(Gebrek):
    """Een plaatselijke uitbuiging van de kademuur uit het wandvlak naar het water."""

    kind: Literal["BuikInWand"] = Field(default="BuikInWand", description="Het concrete gebrekstype.")

    start_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand vanaf het startrak in meters waar de buik begint.",
    )

    eind_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand vanaf het startrak in meters waar de buik eindigt.",
    )

    start_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van het beginobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld P1.12.",
    )

    eind_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "ID van het eindobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld K2.3. "
            "Vul dit veld ook in als slechts één object-ID wordt genoemd en dit expliciet het eindpunt is."
        ),
    )

    lengte_buik_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Lengte van de buik in meters.",
    )

    uitbuiking_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Mate van uitbuiking in centimeters.",
    )

    @computed_field
    @property
    def start_buik_van_startrak_m(self) -> float | NietBeschikbaar:
        """Return the start of the bulge, derived from its end and length if needed."""
        return _start(
            self.start_buik_van_startrak_m_ingevuld,
            self.eind_buik_van_startrak_m_ingevuld,
            self.lengte_buik_m_ingevuld,
        )

    @computed_field
    @property
    def eind_buik_van_startrak_m(self) -> float | NietBeschikbaar:
        """Return the end of the bulge, derived from its start and length if needed."""
        return _eind(
            self.start_buik_van_startrak_m_ingevuld,
            self.eind_buik_van_startrak_m_ingevuld,
            self.lengte_buik_m_ingevuld,
        )

    @computed_field
    @property
    def lengte_buik_m(self) -> float | NietBeschikbaar:
        """Return the length of the bulge, derived from its start and end if needed."""
        return _lengte(
            self.start_buik_van_startrak_m_ingevuld,
            self.eind_buik_van_startrak_m_ingevuld,
            self.lengte_buik_m_ingevuld,
        )


class Scheefstand(Gebrek):
    """Een afwijking van de wand uit de verticale stand."""

    kind: Literal["Scheefstand"] = Field(default="Scheefstand", description="Het concrete gebrekstype.")

    start_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand vanaf het startrak in meters waar de scheefstand begint.",
    )

    eind_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand vanaf het startrak in meters waar de scheefstand eindigt.",
    )

    start_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van het beginobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld P1.12.",
    )

    eind_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "ID van het eindobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld K2.3. "
            "Vul dit veld ook in als slechts één object-ID wordt genoemd en dit expliciet het eindpunt is."
        ),
    )

    lengte_scheefstand_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Lengte van de scheefstand in meters.",
    )

    hoek_graden: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Hoek van de scheefstand in graden, bijvoorbeeld aangeduid met 'hoek' of '°'.",
    )

    @computed_field
    @property
    def start_scheefstand_van_startrak_m(self) -> float | NietBeschikbaar:
        """Return the start of the lean, derived from its end and length if needed."""
        return _start(
            self.start_scheefstand_van_startrak_m_ingevuld,
            self.eind_scheefstand_van_startrak_m_ingevuld,
            self.lengte_scheefstand_m_ingevuld,
        )

    @computed_field
    @property
    def eind_scheefstand_van_startrak_m(self) -> float | NietBeschikbaar:
        """Return the end of the lean, derived from its start and length if needed."""
        return _eind(
            self.start_scheefstand_van_startrak_m_ingevuld,
            self.eind_scheefstand_van_startrak_m_ingevuld,
            self.lengte_scheefstand_m_ingevuld,
        )

    @computed_field
    @property
    def lengte_scheefstand_m(self) -> float | NietBeschikbaar:
        """Return the length of the lean, derived from its start and end if needed."""
        return _lengte(
            self.start_scheefstand_van_startrak_m_ingevuld,
            self.eind_scheefstand_van_startrak_m_ingevuld,
            self.lengte_scheefstand_m_ingevuld,
        )


class LokaalVerdwenenMetselwerk(Gebrek):
    """Metselwerk dat plaatselijk ontbreekt, bijvoorbeeld doordat het is uitgebroken of uitgespoeld."""

    kind: Literal["LokaalVerdwenenMetselwerk"] = Field(
        default="LokaalVerdwenenMetselwerk", description="Het concrete gebrekstype."
    )

    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters. Zoek naar 'vanaf start rak' of een afstand in meters.",
    )

    start_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van het beginobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld P1.12.",
    )

    eind_object_id: BeschikbareTekst = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "ID van het eindobject, zoals een paal of kesp. Extraheer alleen het ID, bijvoorbeeld K2.3. "
            "Vul dit veld ook in als slechts één object-ID wordt genoemd en dit expliciet het eindpunt is."
        ),
    )

    breedte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "Breedte van het verdwenen metselwerk in centimeters; kan als 'breedte', 'b' of eerste maat "
            "in B x H x D staan."
        ),
    )

    hoogte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "Hoogte van het verdwenen metselwerk in centimeters; kan als 'hoogte', 'h' of tweede maat "
            "in B x H x D staan."
        ),
    )

    diepte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=(
            "Diepte van het verdwenen metselwerk in centimeters; kan als 'diepte', 'd' of derde maat "
            "in B x H x D staan."
        ),
    )


class OnderloopsheidschermBeschadigd(Gebrek):
    """Een beschadigd onderloopsheidscherm."""

    kind: Literal["OnderloopsheidschermBeschadigd"] = Field(
        default="OnderloopsheidschermBeschadigd", description="Het concrete gebrekstype."
    )

    is_beschadigd: bool = Field(
        default=True,
        description="True omdat dit model uitsluitend staat voor een beschadigd onderloopsheidscherm.",
    )


class VloerBeschadigd(Gebrek):
    """Een beschadigde vloer van de kademuur."""

    kind: Literal["VloerBeschadigd"] = Field(default="VloerBeschadigd", description="Het concrete gebrekstype.")

    is_beschadigd: bool = Field(
        default=True,
        description="True omdat dit model uitsluitend staat voor een beschadigde vloer.",
    )


class OnbekendGebrek(Gebrek):
    """Een beschreven gebrek dat niet bij een bekend gebrekstype past."""

    kind: Literal["OnbekendGebrek"] = Field(default="OnbekendGebrek", description="Het concrete gebrekstype.")

    voorstel_gebrek: str = Field(
        description="Voorstel voor het gebrekstype als het niet bij een bekend gebrekstype past."
    )

    reden_onbekend: str = Field(
        description="Korte uitleg waarom het beschreven gebrek niet bij een van de bekende gebrektypen past."
    )


GebrekVariant = Annotated[
    Scheur
    | ScheurMetselwerk
    | ScheurHout
    | GrondVoerendGat
    | BuikInWand
    | Scheefstand
    | LokaalVerdwenenMetselwerk
    | OnderloopsheidschermBeschadigd
    | VloerBeschadigd
    | OnbekendGebrek,
    Field(discriminator="kind"),
]
