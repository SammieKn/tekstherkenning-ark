from __future__ import annotations

from sqlalchemy import Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.gebrek import Gebrek


class OnderloopsheidschermBeschadigd(Gebrek):
    """Database model for damage to an underseepage screen."""

    __tablename__ = "onderloopsheidscherm_beschadigd"

    id: Mapped[int] = mapped_column(ForeignKey("gebreken.id"), primary_key=True)
    is_beschadigd: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __mapper_args__ = {"polymorphic_identity": "onderloopsheidscherm_beschadigd"}
