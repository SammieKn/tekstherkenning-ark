from __future__ import annotations

import asyncio
from typing import Literal

import pandas as pd
from pydantic import BaseModel, ConfigDict, computed_field

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.llm.gebrek_classificatie import (
    BuikInWandLLM,
    GebrekTypeDetectieLLM,
    GrondVoerendGatLLM,
    LokaalVerdwenenMetselwerkLLM,
    ScheefstandLLM,
    ScheurHoutLLM,
    ScheurLLM,
    ScheurMetselwerkLLM,
)
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.utils import (
    clean_string,
    contains_kesp_id,
    contains_paal_id,
    get_kesp_id,
    get_paal_id,
    is_algemeen_gebrek,
)

logger = get_logger(__name__)


class Gebrek(BaseModel):
    """Model voor een gebrek.

    Properties (berekend)
    ---------------------
    gebrek_type : str
        Het type gebrek (klassenaam van het gebrek).
    """

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class Scheur(Gebrek):
    """Model voor een scheur.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters. Te vinden in de omschrijving
        van de gebrekentabel, bijv. "Op X meter vanaf start rak...".
    lengte_cm : float | NietBeschikbaar
        Lengte van de scheur in centimeters. Te vinden in de omschrijving
        van de gebrekentabel.
    scheurwijdte_mm : float | NietBeschikbaar
        Maximale scheurwijdte in millimeters. Te vinden in de omschrijving
        van de gebrekentabel, vaak als 'SW'.
    """

    afstand_van_startrak_m: float | NietBeschikbaar = NietBeschikbaar.LEEG
    lengte_cm: float | NietBeschikbaar = NietBeschikbaar.LEEG
    scheurwijdte_mm: float | NietBeschikbaar = NietBeschikbaar.LEEG


class ScheurMetselwerk(Scheur):
    """Model voor een scheur in metselwerk.

    Attributes
    ----------
    afstand_van_waterlijn_cm : float | NietBeschikbaar
        Afstand van de waterlijn in centimeters.
    afstand_van_deksloof_cm : float | NietBeschikbaar
        Afstand van de deksloof in centimeters.
    is_inprikbaar : bool | NietBeschikbaar
        Indicatie of de scheur inprikbaar is.
    orientatie : Literal["verticaal", "horizontaal", "diagonaal"] | NietBeschikbaar
        Oriëntatie van de scheur.
    """

    afstand_van_waterlijn_cm: float | NietBeschikbaar = NietBeschikbaar.LEEG
    afstand_van_deksloof_cm: float | NietBeschikbaar = NietBeschikbaar.LEEG
    is_inprikbaar: bool | NietBeschikbaar = NietBeschikbaar.LEEG
    orientatie: Literal["verticaal", "horizontaal", "diagonaal"] | NietBeschikbaar = NietBeschikbaar.LEEG


class ScheurHout(Scheur):
    """Model voor een scheur in hout.

    Attributes
    ----------
    diepte_cm : float | NietBeschikbaar
        Diepte van de scheur in centimeters.
    orientatie : Literal["verticaal", "horizontaal"] | NietBeschikbaar
        Oriëntatie van de scheur.
    """

    diepte_cm: float | NietBeschikbaar = NietBeschikbaar.LEEG
    orientatie: Literal["verticaal", "horizontaal"] | NietBeschikbaar = NietBeschikbaar.LEEG


class GrondVoerendGat(Gebrek):
    """Model voor een grondvoerend gat achter het metselwerk.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    breedte_cm : int | NietBeschikbaar
        Breedte van het gat in centimeters.
    hoogte_cm : int | NietBeschikbaar
        Hoogte van het gat in centimeters.
    diepte_cm : int | NietBeschikbaar
        Diepte van het gat in centimeters.
    """

    afstand_van_startrak_m: float | NietBeschikbaar = NietBeschikbaar.LEEG
    breedte_cm: int | NietBeschikbaar = NietBeschikbaar.LEEG
    hoogte_cm: int | NietBeschikbaar = NietBeschikbaar.LEEG
    diepte_cm: int | NietBeschikbaar = NietBeschikbaar.LEEG


class BuikInWand(Gebrek):
    """Model voor een buik in wand.

    Attributes
    ----------
    start_buik_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen startafstand van het startrak in meters.
    eind_buik_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen eindafstand van het startrak in meters.
    lengte_buik_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen lengte van de buik in meters.
    uitbuiking_cm : int | NietBeschikbaar
        Mate van uitbuiging in centimeters. Te vinden in de omschrijving
        van de gebrekentabel.
    start_buik_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het begin van de buik.
        Wordt afgeleid als niet direct beschikbaar.
    eind_buik_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het einde van de buik.
        Wordt afgeleid als niet direct beschikbaar.
    lengte_buik_m : float | NietBeschikbaar
        Lengte van de buik in meters. Wordt afgeleid als niet direct beschikbaar.
    """

    start_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = NietBeschikbaar.LEEG
    eind_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = NietBeschikbaar.LEEG
    lengte_buik_m_ingevuld: float | NietBeschikbaar = NietBeschikbaar.LEEG
    uitbuiking_cm: int | NietBeschikbaar = NietBeschikbaar.LEEG

    @computed_field
    @property
    def start_buik_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van de start van de buik."""

        if isinstance(self.start_buik_van_startrak_m_ingevuld, float):
            return self.start_buik_van_startrak_m_ingevuld

        if isinstance(self.eind_buik_van_startrak_m_ingevuld, float) and isinstance(self.lengte_buik_m_ingevuld, float):
            return self.eind_buik_van_startrak_m_ingevuld - self.lengte_buik_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def eind_buik_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van het eind van de buik."""

        if isinstance(self.eind_buik_van_startrak_m_ingevuld, float):
            return self.eind_buik_van_startrak_m_ingevuld

        if isinstance(self.start_buik_van_startrak_m_ingevuld, float) and isinstance(
            self.lengte_buik_m_ingevuld, float
        ):
            return self.start_buik_van_startrak_m_ingevuld + self.lengte_buik_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def lengte_buik_m(self) -> float | NietBeschikbaar:
        """Lengte van de buik in meters. Wordt afgeleid van de start en eind van de buik."""

        if isinstance(self.lengte_buik_m_ingevuld, float):
            return self.lengte_buik_m_ingevuld

        if isinstance(self.start_buik_van_startrak_m_ingevuld, float) and isinstance(
            self.eind_buik_van_startrak_m_ingevuld, float
        ):
            return self.eind_buik_van_startrak_m_ingevuld - self.start_buik_van_startrak_m_ingevuld

        return NietBeschikbaar.LEEG


class Scheefstand(Gebrek):
    """Model voor scheefstand.

    Attributes
    ----------
    start_scheefstand_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen startafstand van het startrak in meters.
    eind_scheefstand_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen eindafstand van het startrak in meters.
    lengte_scheefstand_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen lengte van de scheefstand in meters.
    hoek_graden : int | NietBeschikbaar
        Hoek van de scheefstand in graden. Te vinden in de omschrijving
        van de gebrekentabel indien vermeld.
    start_scheefstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het begin van de scheefstand.
        Wordt afgeleid als niet direct beschikbaar.
    eind_scheefstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het einde van de scheefstand.
        Wordt afgeleid als niet direct beschikbaar.
    lengte_scheefstand_m : float | NietBeschikbaar
        Lengte van de scheefstand in meters. Wordt afgeleid als niet direct beschikbaar.
    """

    start_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = NietBeschikbaar.LEEG
    eind_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = NietBeschikbaar.LEEG
    lengte_scheefstand_m_ingevuld: float | NietBeschikbaar = NietBeschikbaar.LEEG
    hoek_graden: int | NietBeschikbaar = NietBeschikbaar.LEEG

    @computed_field
    @property
    def start_scheefstand_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van de start van de scheefstand."""

        if isinstance(self.start_scheefstand_van_startrak_m_ingevuld, float):
            return self.start_scheefstand_van_startrak_m_ingevuld

        if isinstance(self.eind_scheefstand_van_startrak_m_ingevuld, float) and isinstance(
            self.lengte_scheefstand_m_ingevuld, float
        ):
            return self.eind_scheefstand_van_startrak_m_ingevuld - self.lengte_scheefstand_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def eind_scheefstand_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van het eind van de scheefstand."""

        if isinstance(self.eind_scheefstand_van_startrak_m_ingevuld, float):
            return self.eind_scheefstand_van_startrak_m_ingevuld

        if isinstance(self.start_scheefstand_van_startrak_m_ingevuld, float) and isinstance(
            self.lengte_scheefstand_m_ingevuld, float
        ):
            return self.start_scheefstand_van_startrak_m_ingevuld + self.lengte_scheefstand_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def lengte_scheefstand_m(self) -> float | NietBeschikbaar:
        """Lengte van de scheefstand in meters. Wordt afgeleid van de start en eind van de scheefstand."""

        if isinstance(self.lengte_scheefstand_m_ingevuld, float):
            return self.lengte_scheefstand_m_ingevuld

        if isinstance(self.start_scheefstand_van_startrak_m_ingevuld, float) and isinstance(
            self.eind_scheefstand_van_startrak_m_ingevuld, float
        ):
            return self.eind_scheefstand_van_startrak_m_ingevuld - self.start_scheefstand_van_startrak_m_ingevuld

        return NietBeschikbaar.LEEG


class LokaalVerdwenenMetselwerk(Gebrek):
    """Model voor lokaal verdwenen metselwerk.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    breedte_cm : int | NietBeschikbaar
        Breedte van het verdwenen metselwerk in centimeters.
    hoogte_cm : int | NietBeschikbaar
        Hoogte van het verdwenen metselwerk in centimeters.
    diepte_cm : int | NietBeschikbaar
        Diepte van het verdwenen metselwerk in centimeters.
    """

    afstand_van_startrak_m: float | NietBeschikbaar = NietBeschikbaar.LEEG
    breedte_cm: int | NietBeschikbaar = NietBeschikbaar.LEEG
    hoogte_cm: int | NietBeschikbaar = NietBeschikbaar.LEEG
    diepte_cm: int | NietBeschikbaar = NietBeschikbaar.LEEG


class OnderloopsheidschermBeschadigd(Gebrek):
    """Model voor een onderloopsheidscherm."""

    is_beschadigd: bool = True
