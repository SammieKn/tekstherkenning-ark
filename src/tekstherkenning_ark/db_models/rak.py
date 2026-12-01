from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.boorweerstandsmeting import Boorweerstandsmeting
    from tekstherkenning_ark.db_models.houtmonster import Houtmonster
    from tekstherkenning_ark.db_models.kesp import Kesp
    from tekstherkenning_ark.db_models.nomic_record import NomicRecord
    from tekstherkenning_ark.db_models.paal import Paal
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel


class Rak(RakBaseModel):
    """Database model for a quay section and its related records."""

    __tablename__ = "rakken"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    raknaam: Mapped[str] = mapped_column(String, nullable=False)
    totale_lengte_m: Mapped[float] = mapped_column(Float, nullable=False)

    rakdelen: Mapped[list[Rakdeel]] = relationship(
        "Rakdeel",
        back_populates="rak",
        foreign_keys="Rakdeel.rak_id",
        cascade="all, delete-orphan",
    )
    unassigned_palen: Mapped[list[Paal]] = relationship(
        "Paal",
        foreign_keys="Paal.rak_id",
        back_populates="rak",
        cascade="all, delete-orphan",
    )
    unassigned_kespen: Mapped[list[Kesp]] = relationship(
        "Kesp",
        foreign_keys="Kesp.rak_id",
        back_populates="rak",
        cascade="all, delete-orphan",
    )
    unassigned_houtmonsters: Mapped[list[Houtmonster]] = relationship(
        "Houtmonster",
        foreign_keys="Houtmonster.rak_id",
        back_populates="rak",
        cascade="all, delete-orphan",
    )
    boorweerstandsmetingen: Mapped[list[Boorweerstandsmeting]] = relationship(
        "Boorweerstandsmeting",
        back_populates="rak",
        foreign_keys="Boorweerstandsmeting.rak_id",
        cascade="all, delete-orphan",
    )
    nomic_document: Mapped[list[NomicRecord]] = relationship(
        "NomicRecord",
        primaryjoin="and_(Rak.id == NomicRecord.rak_id, NomicRecord.category == 'document')",
        foreign_keys="NomicRecord.rak_id",
        cascade="all, delete-orphan",
        overlaps="nomic_samenvattingen,nomic_wijzigingen",
    )
    nomic_samenvattingen: Mapped[list[NomicRecord]] = relationship(
        "NomicRecord",
        primaryjoin="and_(Rak.id == NomicRecord.rak_id, NomicRecord.category == 'samenvatting')",
        foreign_keys="NomicRecord.rak_id",
        cascade="all, delete-orphan",
        overlaps="nomic_document,nomic_wijzigingen",
    )
    nomic_wijzigingen: Mapped[list[NomicRecord]] = relationship(
        "NomicRecord",
        primaryjoin="and_(Rak.id == NomicRecord.rak_id, NomicRecord.category == 'wijziging')",
        foreign_keys="NomicRecord.rak_id",
        cascade="all, delete-orphan",
        overlaps="nomic_document,nomic_samenvattingen",
    )

    __mapper_args__ = {"polymorphic_identity": "rak"}
