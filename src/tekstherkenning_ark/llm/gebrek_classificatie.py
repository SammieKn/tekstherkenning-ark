"""LLM classificatie modellen voor gebreken.

Dit module bevat Pydantic modellen die gebruikt worden om gebrekenomschrijvingen
te classificeren via Azure OpenAI. Elk model extraheert specifieke attributen
uit de omschrijvingstekst.
"""

from __future__ import annotations

from typing import ClassVar, Literal

from pydantic import BaseModel, Field

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.llm.llmclassifier import LLMClassifier


class GebrekTypeDetectieLLM(LLMClassifier):
    """LLM model voor detectie van gebrektype(n) in een omschrijving.

    Dit model bepaalt welke type(n) gebrek(en) aanwezig zijn in een
    gebrekomschrijving. Het kan meerdere types detecteren indien deze
    samen voorkomen in één omschrijving.

    Attributes
    ----------
    is_scheur : bool
        Indicatie of er sprake is van een scheur.
    is_grondvoerend_gat : bool
        Indicatie of er sprake is van een grondvoerend gat.
    is_verdwenen_metselwerk : bool
        Indicatie of er sprake is van verdwenen of ontbrekend metselwerk.
    is_buik_in_wand : bool
        Indicatie of er sprake is van een buik in de wand.
    is_scheefstand : bool
        Indicatie of er sprake is van scheefstand.
    is_onderloopsheidscherm : bool
        Indicatie of er sprake is van een beschadigd onderloopsheidscherm.
    """

    _systeem_prompt: ClassVar[
        str
    ] = """Je bent een expert in het analyseren van gebrekenomschrijvingen van kademuren.
Bepaal welke type(n) gebrek(en) aanwezig zijn in de omschrijving.

Een omschrijving kan meerdere types bevatten. Bij meerdere types staan meer waardes op True. 
Analyseer de tekst zorgvuldig en maak onderscheid tussen de verschillende nuances:

1. **Scheur**: Een scheur, barst of spleet in het materiaal.
   Zoek naar woorden zoals: "scheur", "scheuren", "barst", "spleet"

2. **Grondvoerend gat**: Een gat achter het metselwerk waar grond doorheen stroomt of kan stromen.
   Dit is specifiek een gat met mogelijke grondvoerende werking.
   Zoek naar woorden zoals: "grondvoerend", "grondvoerend gat". Bijvoorbeeld een slecht gedicht gat.
   
3. **Verdwenen metselwerk**: Metselwerk dat ontbreekt, is uitgespoeld of lokaal beschadigd is,
   ZONDER dat expliciet wordt vermeld dat het grondvoerend is.
   Zoek naar woorden zoals: 
   - "ontbreekt", "ontbrekend" (metselwerk)
   - "uitgebroken", "uitgespoeld" (metselwerk)
   - "verdwenen" (metselwerk)
   - "gat in metselwerk" (zonder grondvoerend)
   - "vermist metselwerk"
   - "lokale beschadiging metselwerk"

4. **Buik in wand**: Een uitbuiging of buik in de kademuur. Zoek naar woorden als: "buik", "uitbuiging", "buigt uit", "uitgebogen", "naar voren gekomen"

5. **Scheefstand**: De wand staat niet verticaal maar wijkt af van de loodrechte stand,
   ZONDER dat er sprake is van een duidelijke buik.
   Zoek naar woorden zoals: 
   - "scheefstand", "scheef"
   - "wijkt af", "afwijking" (van verticaal)
   - "naar het water" (in context van afwijking)
   - "niet verticaal", "niet loodrecht"
   - "overhelt", "schuin"

6. **Onderloopsheidscherm**: Beschadigd onderloopsheidscherm.
   Zoek naar woorden zoals: "scherm", "onderloopsheidscherm", "grondkerend scherm"

LET OP: 
- Een omschrijving kan meerdere gebrektypes bevatten.
- Maak onderscheid tussen grondvoerend gat en verdwenen metselwerk op basis van expliciete vermelding van "grondvoerend".
- Maak onderscheid tussen buik in wand en scheefstand: een buik is een uitbuiging, scheefstand is een afwijking van verticaal."""

    is_scheur: bool = Field(
        default=False,
        description="True als de omschrijving een scheur beschrijft",
    )
    is_grondvoerend_gat: bool = Field(
        default=False,
        description="True als de omschrijving een grondvoerend gat beschrijft (gat waar grond doorheen stroomt)",
    )
    is_verdwenen_metselwerk: bool = Field(
        default=False,
        description="True als de omschrijving verdwenen/ontbrekend metselwerk beschrijft (zonder grondvoerende werking)",
    )
    is_buik_in_wand: bool = Field(
        default=False,
        description="True als de omschrijving een buik of uitbuiging in de wand beschrijft.",
    )
    is_scheefstand: bool = Field(
        default=False,
        description="True als de omschrijving scheefstand of afwijking beschrijft (zonder buik).",
    )
    is_onderloopsheidscherm: bool = Field(
        default=False,
        description="True als de omschrijving een beschadigd onderloopsheidscherm beschrijft",
    )


class ScheurLLM(LLMClassifier):
    """Basis model voor scheur attributen (geen eigen systeem prompt).

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    start_object_id : str | NietBeschikbaar
        ID van het beginobject, zoals een paal of kesp.
    eind_object_id : str | NietBeschikbaar
        ID van het eindobject. Blijft leeg als slechts één ID wordt genoemd.
    lengte_cm : float | NietBeschikbaar
        Lengte van de scheur in centimeters.
    scheurwijdte_mm : float | NietBeschikbaar
        Maximale scheurwijdte in millimeters.
    """

    _systeem_prompt: ClassVar[str] = """Je bent een expert in het analyseren van gebrekenomschrijvingen van kademuren.
Extraheer informatie over scheuren uit de omschrijving.
Gebruik NietBeschikbaar.LEEG als de informatie niet beschikbaar is,
NietBeschikbaar.NIET_VAN_TOEPASSING als het veld niet van toepassing is,
of NietBeschikbaar.NIET_MEETBAAR als de waarde niet meetbaar is."""

    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="""
        Afstand van het startrak in meters. 
        - Zoek naar 'Op X meter vanaf start rak' of 'vanaf startrak'.
        - Als een object genoemd wordt, zoals een brug, dan is dat het startrak.
        """,
    )
    start_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van begin object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID",
    )
    eind_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van eind object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID. Als alleen 1 ID wordt genoemd, bijvoorbeeld 'gebrek bij P1.12', laat je deze leeg.",
    )
    lengte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="De lengte van de scheur in centimeters. Kan aangegeven worden als 'lengte', 'hoogte', ... Belangrijkste is dat de dimensie toegewezen wordt aan de scheur",
    )
    scheurwijdte_mm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Maximale scheurwijdte in millimeters. Vaak aangegeven als 'SW' of 'scheurwijdte'.",
    )


class ScheurMetselwerkLLM(ScheurLLM):
    """LLM model voor scheur in metselwerk classificatie.

    Attributes
    ----------
    lengte_cm : float | NietBeschikbaar
        Lengte van de scheur in centimeters.
    scheurwijdte_mm : float | NietBeschikbaar
        Maximale scheurwijdte in millimeters.
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    start_object_id : str | NietBeschikbaar
        ID van het beginobject, zoals een paal of kesp.
    eind_object_id : str | NietBeschikbaar
        ID van het eindobject. Blijft leeg als slechts één ID wordt genoemd.
    afstand_van_waterlijn_cm : float | NietBeschikbaar
        Afstand van de waterlijn in centimeters.
    afstand_van_deksloof_cm : float | NietBeschikbaar
        Afstand van de deksloof in centimeters.
    is_inprikbaar : bool | NietBeschikbaar
        Indicatie of de scheur inprikbaar is.
    orientatie : Literal["verticaal", "horizontaal", "diagonaal"] | NietBeschikbaar
        Oriëntatie van de scheur.
    """

    _systeem_prompt: ClassVar[str] = """Je bent een expert in het analyseren van gebrekenomschrijvingen van kademuren.
Extraheer informatie over scheuren in metselwerk uit de omschrijving.
Gebruik NietBeschikbaar.LEEG als de informatie niet beschikbaar is,
NietBeschikbaar.NIET_VAN_TOEPASSING als het veld niet van toepassing is,
of NietBeschikbaar.NIET_MEETBAAR als de waarde niet meetbaar is."""

    afstand_van_waterlijn_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van de waterlijn in centimeters. Zoek naar 'waterlijn' of 'WL'.",
    )
    afstand_van_deksloof_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van de deksloof in centimeters. Zoek naar 'deksloof'.",
    )
    is_inprikbaar: bool | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Indicatie of de scheur inprikbaar is. Zoek naar 'inprikbaar'.",
    )
    orientatie: Literal["verticaal", "horizontaal", "diagonaal"] | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Oriëntatie van de scheur: verticaal, horizontaal of diagonaal.",
    )


class ScheurHoutLLM(ScheurLLM):
    """LLM model voor scheur in hout classificatie.

    Attributes
    ----------
    lengte_cm : float | NietBeschikbaar
        Lengte van de scheur in centimeters.
    scheurwijdte_mm : float | NietBeschikbaar
        Maximale scheurwijdte in millimeters.
    start_object_id : str | NietBeschikbaar
        ID van het beginobject, zoals een paal of kesp.
    eind_object_id : str | NietBeschikbaar
        ID van het eindobject. Blijft leeg als slechts één ID wordt genoemd.
    diepte_cm : float | NietBeschikbaar
        Diepte van de scheur in centimeters.
    orientatie : Literal["verticaal", "horizontaal"] | NietBeschikbaar
        Oriëntatie van de scheur.
    """

    _systeem_prompt: ClassVar[str] = """Je bent een expert in het analyseren van gebrekenomschrijvingen van kademuren.
Extraheer informatie over scheuren in hout (palen, kespen) uit de omschrijving.
Gebruik NietBeschikbaar.LEEG als de informatie niet beschikbaar is,
NietBeschikbaar.NIET_VAN_TOEPASSING als het veld niet van toepassing is,
of NietBeschikbaar.NIET_MEETBAAR als de waarde niet meetbaar is."""

    diepte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Diepte van de scheur in centimeters. Zoek naar 'diepte'.",
    )
    orientatie: Literal["verticaal", "horizontaal"] | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Oriëntatie van de scheur: verticaal of horizontaal.",
    )


class GrondVoerendGatLLM(LLMClassifier):
    """LLM model voor grondvoerend gat classificatie.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    start_object_id : str | NietBeschikbaar
        ID van het beginobject, zoals een paal of kesp.
    eind_object_id : str | NietBeschikbaar
        ID van het eindobject. Blijft leeg als slechts één ID wordt genoemd.
    breedte_cm : int | NietBeschikbaar
        Breedte van het gat in centimeters.
    hoogte_cm : int | NietBeschikbaar
        Hoogte van het gat in centimeters.
    diepte_cm : int | NietBeschikbaar
        Diepte van het gat in centimeters.
    """

    _systeem_prompt: ClassVar[str] = """
    Een grondvoerend gat is een gat in de bovenbouw van de kademuur waar grond doorheen kan stromen.
    De bovenbouw is het deel van de kademuur boven de vloer, bijvoorbeeld het metselwerk of betonnen wand.
    De vloer en onderloopsheidscherm zijn GEEN onderdeel van de bovenbouw.
    """

    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters. Zoek naar 'vanaf start rak' of 'meter'.",
    )
    start_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van begin object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID",
    )
    eind_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van eind object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID. Als alleen 1 ID wordt genoemd, bijvoorbeeld 'gebrek bij P1.12', laat je deze leeg.",
    )
    breedte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Breedte van het gat in centimeters. Zoek naar 'breedte', 'b' of 'b x h x d'.",
    )
    hoogte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Hoogte van het gat in centimeters. Zoek naar 'hoogte', 'h' of 'b x h x d'.",
    )
    diepte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Diepte van het gat in centimeters. Zoek naar 'diepte', 'd' of 'b x h x d'.",
    )


class BuikInWandLLM(LLMClassifier):
    """LLM model voor buik in wand classificatie.

    Attributes
    ----------
    start_buik_van_startrak_m_ingevuld : float | NietBeschikbaar
        Afstand van het startrak in meters waar de buik begint.
    eind_buik_van_startrak_m_ingevuld : float | NietBeschikbaar
        Afstand van het startrak in meters waar de buik eindigt.
    start_object_id : str | NietBeschikbaar
        ID van het beginobject, zoals een paal of kesp.
    eind_object_id : str | NietBeschikbaar
        ID van het eindobject. Blijft leeg als slechts één ID wordt genoemd.
    lengte_buik_m_ingevuld : float | NietBeschikbaar
        Lengte van de buik in meters.
    uitbuiking_cm : int | NietBeschikbaar
        Mate van uitbuiging in centimeters.
    """

    _systeem_prompt: ClassVar[str] = """Je bent een expert in het analyseren van gebrekenomschrijvingen van kademuren.
Extraheer informatie over buik in wand (uitbuiging van de kademuur) uit de omschrijving.
Gebruik NietBeschikbaar.LEEG als de informatie niet beschikbaar is,
NietBeschikbaar.NIET_VAN_TOEPASSING als het veld niet van toepassing is,
of NietBeschikbaar.NIET_MEETBAAR als de waarde niet meetbaar is."""
    start_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters waar de buik begint. Zoek naar 'buik begint op X meter vanaf start rak' of 'vanaf startrak'.",
    )
    eind_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters waar de buik eindigt. Zoek naar 'buik eindigt op X meter vanaf start rak' of 'vanaf startrak'.",
    )
    start_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van begin object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID",
    )
    eind_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van eind object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID. Als alleen 1 ID wordt genoemd, bijvoorbeeld 'gebrek bij P1.12', laat je deze leeg.",
    )
    lengte_buik_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Lengte van de buik in meters. Zoek naar 'lengte buik' of 'buik is X meter lang'.",
    )
    uitbuiking_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Mate van uitbuiging in centimeters. Zoek naar 'uitbuiging' of 'buik'.",
    )


class ScheefstandLLM(LLMClassifier):
    """LLM model voor scheefstand classificatie.

    Attributes
    ----------
    start_scheefstand_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen startafstand van het startrak in meters.
    eind_scheefstand_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen eindafstand van het startrak in meters.
    start_object_id : str | NietBeschikbaar
        ID van het beginobject, zoals een paal of kesp.
    eind_object_id : str | NietBeschikbaar
        ID van het eindobject. Blijft leeg als slechts één ID wordt genoemd.
    lengte_scheefstand_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen lengte van de scheefstand in meters.
    hoek_graden : int | NietBeschikbaar
        Hoek van de scheefstand in graden.
    """

    _systeem_prompt: ClassVar[str] = """Je bent een expert in het analyseren van gebrekenomschrijvingen van kademuren.
Extraheer informatie over scheefstand uit de omschrijving.
Gebruik NietBeschikbaar.LEEG als de informatie niet beschikbaar is,
NietBeschikbaar.NIET_VAN_TOEPASSING als het veld niet van toepassing is,
of NietBeschikbaar.NIET_MEETBAAR als de waarde niet meetbaar is."""

    start_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters waar de scheefstand begint. Zoek naar 'scheefstand begint op X meter vanaf start rak' of 'vanaf startrak'.",
    )
    eind_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters waar de scheefstand eindigt. Zoek naar 'scheefstand eindigt op X meter vanaf start rak' of 'vanaf startrak'.",
    )
    start_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van begin object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID",
    )
    eind_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van eind object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID. Als alleen 1 ID wordt genoemd, bijvoorbeeld 'gebrek bij P1.12', laat je deze leeg.",
    )
    lengte_scheefstand_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Lengte van de scheefstand in meters. Zoek naar 'lengte scheefstand' of 'scheefstand is X meter lang'.",
    )
    hoek_graden: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Hoek van de scheefstand in graden. Zoek naar 'hoek', 'graden' of '°'.",
    )


class LokaalVerdwenenMetselwerkLLM(LLMClassifier):
    """LLM model voor lokaal verdwenen metselwerk classificatie.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    start_object_id : str | NietBeschikbaar
        ID van het beginobject, zoals een paal of kesp.
    eind_object_id : str | NietBeschikbaar
        ID van het eindobject. Blijft leeg als slechts één ID wordt genoemd.
    breedte_cm : int | NietBeschikbaar
        Breedte van het verdwenen metselwerk in centimeters.
    hoogte_cm : int | NietBeschikbaar
        Hoogte van het verdwenen metselwerk in centimeters.
    diepte_cm : int | NietBeschikbaar
        Diepte van het verdwenen metselwerk in centimeters.
    """

    _systeem_prompt: ClassVar[str] = """Je bent een expert in het analyseren van gebrekenomschrijvingen van kademuren.
Extraheer informatie over lokaal verdwenen metselwerk uit de omschrijving.
Dit betreft metselwerk dat ontbreekt, is uitgespoeld, of beschadigd is.
Gebruik NietBeschikbaar.LEEG als de informatie niet beschikbaar is,
NietBeschikbaar.NIET_VAN_TOEPASSING als het veld niet van toepassing is,
of NietBeschikbaar.NIET_MEETBAAR als de waarde niet meetbaar is."""

    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Afstand van het startrak in meters. Zoek naar 'vanaf start rak' of 'meter'.",
    )
    start_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van begin object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID",
    )
    eind_object_id: str | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="ID van eind object, zoals een paal of kesp. Zoek naar patronen als P1.12 of K2.3. Extraheer alleen het ID. Als alleen 1 ID wordt genoemd, bijvoorbeeld 'gebrek bij P1.12', laat je deze leeg.",
    )
    breedte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Breedte van het verdwenen metselwerk in centimeters. Zoek naar 'breedte', 'b' of 'b x h x d'.",
    )
    hoogte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Hoogte van het verdwenen metselwerk in centimeters. Zoek naar 'hoogte', 'h' of 'b x h x d'.",
    )
    diepte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description="Diepte van het verdwenen metselwerk in centimeters. Zoek naar 'diepte', 'd' of 'b x h x d'.",
    )
