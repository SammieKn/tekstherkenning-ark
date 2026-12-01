from __future__ import annotations

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import JSONValue
from tekstherkenning_ark.db_models.scheur import Scheur
from tekstherkenning_ark.enums import NietBeschikbaar


class ScheurHout(Scheur):
    """Database model for a crack in wood."""

    __tablename__ = "scheuren_hout"

    id: Mapped[int] = mapped_column(ForeignKey("scheuren.id"), primary_key=True)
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

    __mapper_args__ = {"polymorphic_identity": "scheur_hout"}
