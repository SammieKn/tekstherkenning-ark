from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class Rak(Base):
    """Scalar database fields for a rak."""

    __tablename__ = "rakken"

    id: Mapped[int] = mapped_column(primary_key=True)
    raknaam: Mapped[str] = mapped_column(Text)
    totale_lengte_m: Mapped[str] = mapped_column(Text)
    opmerkingen: Mapped[str] = mapped_column(Text, default="")
    aantal_rakdelen: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    JSONValueopmerkingen: Mapped[str | None] = mapped_column(Text)
