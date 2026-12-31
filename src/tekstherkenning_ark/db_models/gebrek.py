from typing import Any

from sqlalchemy import JSON, Boolean, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Scheur(Base):
    """Database fields for a scheur."""

    __tablename__ = "scheuren"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="Scheur")
    afstand_van_startrak_m: Mapped[str] = mapped_column(Text, default="")
    start_object_id: Mapped[str] = mapped_column(Text, default="")
    eind_object_id: Mapped[str] = mapped_column(Text, default="")
    lengte_cm: Mapped[str] = mapped_column(Text, default="")
    scheurwijdte_mm: Mapped[str] = mapped_column(Text, default="")


class ScheurMetselwerk(Base):
    """Database fields for a scheur in metselwerk."""

    __tablename__ = "scheuren_metselwerk"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="ScheurMetselwerk")
    afstand_van_startrak_m: Mapped[str] = mapped_column(Text, default="")
    start_object_id: Mapped[str] = mapped_column(Text, default="")
    eind_object_id: Mapped[str] = mapped_column(Text, default="")
    lengte_cm: Mapped[str] = mapped_column(Text, default="")
    scheurwijdte_mm: Mapped[str] = mapped_column(Text, default="")
    afstand_van_waterlijn_cm: Mapped[str] = mapped_column(Text, default="")
    afstand_van_deksloof_cm: Mapped[str] = mapped_column(Text, default="")
    is_inprikbaar: Mapped[str] = mapped_column(Text, default="")
    orientatie: Mapped[str] = mapped_column(Text, default="")


class ScheurHout(Base):
    """Database fields for a scheur in hout."""

    __tablename__ = "scheuren_hout"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="ScheurHout")
    afstand_van_startrak_m: Mapped[str] = mapped_column(Text, default="")
    start_object_id: Mapped[str] = mapped_column(Text, default="")
    eind_object_id: Mapped[str] = mapped_column(Text, default="")
    lengte_cm: Mapped[str] = mapped_column(Text, default="")
    scheurwijdte_mm: Mapped[str] = mapped_column(Text, default="")
    diepte_cm: Mapped[str] = mapped_column(Text, default="")
    orientatie: Mapped[str] = mapped_column(Text, default="")


class GrondVoerendGat(Base):
    """Database fields for a grondvoerend gat."""

    __tablename__ = "grond_voerende_gaten"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="GrondVoerendGat")
    afstand_van_startrak_m: Mapped[str] = mapped_column(Text, default="")
    start_object_id: Mapped[str] = mapped_column(Text, default="")
    eind_object_id: Mapped[str] = mapped_column(Text, default="")
    breedte_cm: Mapped[str] = mapped_column(Text, default="")
    hoogte_cm: Mapped[str] = mapped_column(Text, default="")
    diepte_cm: Mapped[str] = mapped_column(Text, default="")


class BuikInWand(Base):
    """Database fields for a buik in de wand."""

    __tablename__ = "buiken_in_wand"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="BuikInWand")
    start_buik_van_startrak_m_ingevuld: Mapped[str] = mapped_column(Text, default="")
    eind_buik_van_startrak_m_ingevuld: Mapped[str] = mapped_column(Text, default="")
    start_object_id: Mapped[str] = mapped_column(Text, default="")
    eind_object_id: Mapped[str] = mapped_column(Text, default="")
    lengte_buik_m_ingevuld: Mapped[str] = mapped_column(Text, default="")
    uitbuiking_cm: Mapped[str] = mapped_column(Text, default="")


class Scheefstand(Base):
    """Database fields for scheefstand."""

    __tablename__ = "scheefstanden"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="Scheefstand")
    start_scheefstand_van_startrak_m_ingevuld: Mapped[str] = mapped_column(Text, default="")
    eind_scheefstand_van_startrak_m_ingevuld: Mapped[str] = mapped_column(Text, default="")
    start_object_id: Mapped[str] = mapped_column(Text, default="")
    eind_object_id: Mapped[str] = mapped_column(Text, default="")
    lengte_scheefstand_m_ingevuld: Mapped[str] = mapped_column(Text, default="")
    hoek_graden: Mapped[str] = mapped_column(Text, default="")


class LokaalVerdwenenMetselwerk(Base):
    """Database fields for lokaal verdwenen metselwerk."""

    __tablename__ = "lokaal_verdwenen_metselwerk"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="LokaalVerdwenenMetselwerk")
    afstand_van_startrak_m: Mapped[str] = mapped_column(Text, default="")
    start_object_id: Mapped[str] = mapped_column(Text, default="")
    eind_object_id: Mapped[str] = mapped_column(Text, default="")
    breedte_cm: Mapped[str] = mapped_column(Text, default="")
    hoogte_cm: Mapped[str] = mapped_column(Text, default="")
    diepte_cm: Mapped[str] = mapped_column(Text, default="")


class OnderloopsheidschermBeschadigd(Base):
    """Database fields for a damaged onderloopsheidscherm."""

    __tablename__ = "onderloopsheidscherm_beschadigd"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="OnderloopsheidschermBeschadigd")
    is_beschadigd: Mapped[bool] = mapped_column(Boolean, default=True)


class VloerBeschadigd(Base):
    """Database fields for a damaged vloer."""

    __tablename__ = "vloer_beschadigd"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="VloerBeschadigd")
    is_beschadigd: Mapped[bool] = mapped_column(Boolean, default=True)


class OnbekendGebrek(Base):
    """Database fields for an unknown defect."""

    __tablename__ = "onbekende_gebreken"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str] = mapped_column(Text, ForeignKey("rakken.raknaam", onupdate="CASCADE"))
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    volgorde: Mapped[int] = mapped_column(default=0)
    gebreksomschrijving_id: Mapped[int | None] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"))
    rakdeel_name: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    codering: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="OnbekendGebrek")
    voorstel_gebrek: Mapped[str] = mapped_column(Text)
    reden_onbekend: Mapped[str] = mapped_column(Text)
