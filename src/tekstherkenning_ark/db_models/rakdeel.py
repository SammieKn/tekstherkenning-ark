from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Rakdeel(Base):
    """Database fields for a rakdeel."""

    __tablename__ = "rakdelen"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str | None] = mapped_column(Text)
    rakdeel_id: Mapped[str] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    omschrijving: Mapped[str] = mapped_column(Text, default="")
    lengte_m_omschrijving: Mapped[str | None] = mapped_column(Text)
    bouwjaar: Mapped[str | None] = mapped_column(Text)
