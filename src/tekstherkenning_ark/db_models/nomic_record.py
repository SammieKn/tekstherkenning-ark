from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from tekstherkenning_ark.db_models.base import Base


class NomicRecord(Base):
    """Database fields for an auxiliary Nomic CSV record."""

    __tablename__ = "nomic_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    rak_id: Mapped[str | None] = mapped_column(Text)
    rakdeel_id: Mapped[str | None] = mapped_column(Text)
    bron: Mapped[str | None] = mapped_column(Text)
    bron_rij: Mapped[str | None] = mapped_column(Text)
    pagina: Mapped[str | None] = mapped_column(Text)
    aantal_rakdelen: Mapped[str | None] = mapped_column(Text)
    aantal_wijzigingen: Mapped[str | None] = mapped_column(Text)
    bedrijf: Mapped[str | None] = mapped_column(Text)
    bron_verwacht: Mapped[str | None] = mapped_column(Text)
    categorie: Mapped[str | None] = mapped_column(Text)
    inspectiedatum: Mapped[str | None] = mapped_column(Text)
    jaar_van_aanleg_tekst: Mapped[str | None] = mapped_column(Text)
    nieuw: Mapped[str | None] = mapped_column(Text)
    objectnaam: Mapped[str | None] = mapped_column(Text)
    ontbrekende_items: Mapped[str | None] = mapped_column(Text)
    opmerkingen: Mapped[str | None] = mapped_column(Text)
    origineel: Mapped[str | None] = mapped_column(Text)
    raknaam: Mapped[str | None] = mapped_column(Text)
    rapport_type: Mapped[str | None] = mapped_column(Text)
    rapportdatum: Mapped[str | None] = mapped_column(Text)
    rapportnummer: Mapped[str | None] = mapped_column(Text)
    reden: Mapped[str | None] = mapped_column(Text)
    rijen_gevonden: Mapped[str | None] = mapped_column(Text)
    rijen_verwacht: Mapped[str | None] = mapped_column(Text)
    rij_sleutel: Mapped[str | None] = mapped_column(Text)
    secties: Mapped[str | None] = mapped_column(Text)
    stadsdeel: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(Text)
    tabel: Mapped[str | None] = mapped_column(Text)
    template: Mapped[str | None] = mapped_column(Text)
    template_versie: Mapped[str | None] = mapped_column(Text)
    toelichting: Mapped[str | None] = mapped_column(Text)
    totale_lengte_m: Mapped[str | None] = mapped_column(Text)
    veld: Mapped[str | None] = mapped_column(Text)
    versie: Mapped[str | None] = mapped_column(Text)
    zekerheid: Mapped[str | None] = mapped_column(Text)
