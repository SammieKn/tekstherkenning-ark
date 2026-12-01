from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.rak_base_model import RakBaseModel

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw


class Onderloopsheidscherm(RakBaseModel):
    """Database model for an underseepage screen."""

    __tablename__ = "onderloopsheidschermen"

    id: Mapped[int] = mapped_column(ForeignKey("rak_base_models.id"), primary_key=True)
    onderbouw_id: Mapped[int] = mapped_column(ForeignKey("onderbouwen.id"), unique=True, nullable=False)
    is_meerdere_locaties: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    onderbouw: Mapped[Onderbouw] = relationship(
        "Onderbouw",
        back_populates="onderloopsheidscherm",
        foreign_keys=[onderbouw_id],
    )

    __mapper_args__ = {"polymorphic_identity": "onderloopsheidscherm"}
