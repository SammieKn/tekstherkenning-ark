from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Vloer(Base):
    """Database fields for a vloer."""

    __tablename__ = "vloeren"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str | None] = mapped_column(Text)
    rakdeel_id: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    materiaal: Mapped[str] = mapped_column(Text)
    bovenkant_vloer_cm_tov_nap: Mapped[str | None] = mapped_column(Text)
    is_meerdere_locaties: Mapped[str | None] = mapped_column(Text)
