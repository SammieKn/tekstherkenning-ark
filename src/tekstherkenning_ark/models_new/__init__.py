"""Flat Pydantic models for rak data.

``Rak`` owns the record collections. Each record has a ``rakdeel_name`` for its
associated rakdeel; it may be absent for rak-wide or unassigned records.
Individual records do not contain other record collections; each classified
defect can reference its original description. Models backed by Nomic source
tables use ``NomicCsvMixin`` to create objects from dataframes;
``Rak.from_nomic`` assembles source records from a Nomic run's artifacts. Rak
can classify construction and defect descriptions and read or write a rak
through the database layer.

Computed fields are not stored in the database. Records that need related records
are linked to their ``Rak``; call ``Rak.link_records`` after appending a record
to a collection.
"""

from tekstherkenning_ark.models_new.boorweerstandsmeting import Boorweerstandsmeting
from tekstherkenning_ark.models_new.bovenbouw import Bovenbouw
from tekstherkenning_ark.models_new.gebrek import (
    BuikInWand,
    Gebrek,
    GebrekVariant,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    OnbekendGebrek,
    OnderloopsheidschermBeschadigd,
    Scheefstand,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
    VloerBeschadigd,
)
from tekstherkenning_ark.models_new.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models_new.houtmonster import Houtmonster
from tekstherkenning_ark.models_new.kesp import Kesp
from tekstherkenning_ark.models_new.nomic_record import NomicRecord
from tekstherkenning_ark.models_new.onderbouw import Onderbouw
from tekstherkenning_ark.models_new.onderloopsheidscherm import Onderloopsheidscherm
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.models_new.paal import Paal
from tekstherkenning_ark.models_new.rak import Rak
from tekstherkenning_ark.models_new.rakdeel import Rakdeel
from tekstherkenning_ark.models_new.rakdeel_info import RakdeelInfo
from tekstherkenning_ark.models_new.toestand_onderdeel import ToestandOnderdeel
from tekstherkenning_ark.models_new.vloer import Vloer

__all__ = [
    "Boorweerstandsmeting",
    "Bovenbouw",
    "BuikInWand",
    "Gebrek",
    "GebrekOmschrijving",
    "GebrekVariant",
    "GrondVoerendGat",
    "Houtmonster",
    "Kesp",
    "LokaalVerdwenenMetselwerk",
    "NomicRecord",
    "OnbekendGebrek",
    "Onderbouw",
    "Onderloopsheidscherm",
    "OnderloopsheidschermBeschadigd",
    "OnverwachtResultaat",
    "Paal",
    "Rak",
    "Rakdeel",
    "RakdeelInfo",
    "Scheefstand",
    "Scheur",
    "ScheurHout",
    "ScheurMetselwerk",
    "ToestandOnderdeel",
    "Vloer",
    "VloerBeschadigd",
]
