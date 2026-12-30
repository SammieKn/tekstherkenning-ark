from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue
from tekstherkenning_ark.enums import NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.gebrek_omschrijving import GebrekOmschrijving


class Gebrek(Base):
    """Base database model for classified defects."""

    __tablename__ = "gebreken"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(80), nullable=False)
    omschrijving_id: Mapped[int] = mapped_column(
        ForeignKey("gebrek_omschrijvingen.id"),
        nullable=False,
    )

    omschrijving: Mapped[GebrekOmschrijving] = relationship("GebrekOmschrijving", foreign_keys=[omschrijving_id])


class BuikInWand(Base):
    """Database model for a bulge in a wall defect."""

    __tablename__ = "buiken_in_wand"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    start_buik_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    eind_buik_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    lengte_buik_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    uitbuiking_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class GrondVoerendGat(Base):
    """Database model for a soil-bearing hole defect."""

    __tablename__ = "grond_voerende_gaten"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    afstand_van_startrak_m: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    breedte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    hoogte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    diepte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class LokaalVerdwenenMetselwerk(Base):
    """Database model for locally missing masonry."""

    __tablename__ = "lokaal_verdwenen_metselwerk"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    afstand_van_startrak_m: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    breedte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    hoogte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    diepte_cm: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class OnbekendGebrek(Base):
    """Database model for an unclassified defect type."""

    __tablename__ = "onbekende_gebreken"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    voorstel_gebrek: Mapped[str] = mapped_column(Text, nullable=False)
    reden_onbekend: Mapped[str] = mapped_column(Text, nullable=False)


class OnderloopsheidschermBeschadigd(Base):
    """Database model for damage to an underseepage screen."""

    __tablename__ = "onderloopsheidscherm_beschadigd"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    is_beschadigd: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Scheefstand(Base):
    """Database model for a leaning defect."""

    __tablename__ = "scheefstanden"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    start_scheefstand_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    eind_scheefstand_van_startrak_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    lengte_scheefstand_m_ingevuld: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    hoek_graden: Mapped[int | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class Scheur(Base):
    """Database model for a crack defect."""

    __tablename__ = "scheuren"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    afstand_van_startrak_m: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    lengte_cm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    scheurwijdte_mm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class ScheurHout(Base):
    """Database model for a crack in wood."""

    __tablename__ = "scheuren_hout"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    afstand_van_startrak_m: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    lengte_cm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    scheurwijdte_mm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    diepte_cm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    orientatie: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class ScheurMetselwerk(Base):
    """Database model for a crack in masonry."""

    __tablename__ = "scheuren_metselwerk"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    start_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    eind_object_id: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    afstand_van_startrak_m: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    lengte_cm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    scheurwijdte_mm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(), default=NietBeschikbaar.LEEG, nullable=False
    )
    afstand_van_waterlijn_cm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    afstand_van_deksloof_cm: Mapped[float | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    is_inprikbaar: Mapped[bool | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )
    orientatie: Mapped[str | NietBeschikbaar] = mapped_column(
        JSONValue(),
        default=NietBeschikbaar.LEEG,
        nullable=False,
    )


class VloerBeschadigd(Base):
    """Database model for a damaged floor defect."""

    __tablename__ = "vloer_beschadigd"

    id: Mapped[int] = mapped_column(primary_key=True)
    omschrijving_id: Mapped[int] = mapped_column(ForeignKey("gebrek_omschrijvingen.id"), nullable=False)
    is_beschadigd: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
