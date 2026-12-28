from __future__ import annotations

from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.gebrek import Gebrek


class OnbekendGebrek(Gebrek):
    """Database model for an unclassified defect type."""

    __tablename__ = "onbekende_gebreken"

    id: Mapped[int] = mapped_column(ForeignKey("gebreken.id"), primary_key=True)
    voorstel_gebrek: Mapped[str] = mapped_column(Text, nullable=False)
    reden_onbekend: Mapped[str] = mapped_column(Text, nullable=False)

    __mapper_args__ = {"polymorphic_identity": "OnbekendGebrek"}
