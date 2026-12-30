from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from tekstherkenning_ark.db_models.base import Base, JSONValue

if TYPE_CHECKING:
    from tekstherkenning_ark.db_models.onderbouw import Onderbouw


class Onderloopsheidscherm(Base):
    """Database model for an underseepage screen."""

    __tablename__ = "onderloopsheidschermen"

    id: Mapped[int] = mapped_column(primary_key=True)
    opmerkingen: Mapped[str] = mapped_column(Text, default="", nullable=False)
    extra_data: Mapped[dict[str, Any]] = mapped_column(JSONValue(), default=dict, nullable=False)
    onderbouw_id: Mapped[int] = mapped_column(ForeignKey("onderbouwen.id"), unique=True, nullable=False)
    is_meerdere_locaties: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    onderbouw: Mapped[Onderbouw] = relationship(
        "Onderbouw",
        back_populates="onderloopsheidscherm",
        foreign_keys=[onderbouw_id],
    )
