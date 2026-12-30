from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class ToestandOnderdeel(Base):
    """Database fields for a component condition."""

    __tablename__ = "toestand_onderdelen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str | None] = mapped_column(Text)
    rakdeel_id: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    model_pad: Mapped[str | None] = mapped_column(Text)
    onderdeel: Mapped[str | None] = mapped_column(Text)
    constructie_onderdeel: Mapped[str] = mapped_column(Text)
    aangetast: Mapped[str] = mapped_column(Text)
