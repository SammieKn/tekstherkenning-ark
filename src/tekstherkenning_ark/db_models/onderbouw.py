from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel
from tekstherkenning_ark.enums import MateriaalFundering, MateriaalOnderbouw, NietBeschikbaar

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.kesp import Kesp
    from tekstherkenning_ark.db_models.onderloopsheidscherm import Onderloopsheidscherm
    from tekstherkenning_ark.db_models.paal import Paal
    from tekstherkenning_ark.db_models.rakdeel import Rakdeel
    from tekstherkenning_ark.db_models.vloer import Vloer


class Onderbouw(RakBaseModel):
    """Database model for the substructure of a Rakdeel."""

    __tablename__ = "onderbouwen"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    rakdeel_id: Mapped[int] = mapped_column(ForeignKey("rakdelen.id"), unique=True, nullable=False)
    materiaal: Mapped[MateriaalOnderbouw | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)
    materiaal_fundering: Mapped[MateriaalFundering | NietBeschikbaar] = mapped_column(JSONValue(), nullable=False)

    rakdeel: Mapped[Rakdeel] = relationship(
        "Rakdeel",
        back_populates="onderbouw",
        foreign_keys=[rakdeel_id],
    )
    kespen: Mapped[list[Kesp]] = relationship(
        "Kesp",
        back_populates="onderbouw",
        foreign_keys="Kesp.onderbouw_id",
        cascade="all, delete-orphan",
    )
    palen: Mapped[list[Paal]] = relationship(
        "Paal",
        back_populates="onderbouw",
        foreign_keys="Paal.onderbouw_id",
        cascade="all, delete-orphan",
    )
    vloer: Mapped[Vloer | None] = relationship(
        "Vloer",
        back_populates="onderbouw",
        foreign_keys="Vloer.onderbouw_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    onderloopsheidscherm: Mapped[Onderloopsheidscherm | None] = relationship(
        "Onderloopsheidscherm",
        back_populates="onderbouw",
        foreign_keys="Onderloopsheidscherm.onderbouw_id",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __mapper_args__ = {"polymorphic_identity": "onderbouw"}
