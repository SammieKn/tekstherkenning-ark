from __future__ import annotations

from pathlib import Path

import pandas as pd
from pydantic import computed_field

from tekstherkenning_ark import constants
from tekstherkenning_ark.enums import AansluitingStatus, MateriaalOnderbouw, NietBeschikbaar, SchoorStand
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models.gebrek import Gebrek, Scheefstand, Scheur, ScheurHout
from tekstherkenning_ark.models.houtmonster import Houtmonster
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv
from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.models.rak_base_model import RakBaseModel

logger = get_logger(__name__)


class Paal(RakBaseModel):
    """Paal (Foundation Pile).

    Attributes:
        paal_nummer: Nummer van de paal binnen de paalrij.
        diameter_haaks: Diameter haaks op de gevel in mm.
        diameter_parallel: Diameter parallel aan de gevel in mm.
        diameter_gemiddeld: Gemiddelde diameter in mm.
        hoh_afstand_cm: Hart-op-hart afstand tussen palen in cm.
        hoh_paalnummer: Paalnummer waarmee de hoh_afstand gemeten is.
        schoor_graden: Schoorstand van de paal in graden.
        schoor_richting: Richting van de schoorstand (PNV/PNA/LR).
        afstand_frontwand_cm: Afstand tot de frontwand in cm.
        is_scheefstand: Indicatie of er scheefstand is geconstateerd.
        is_paalbreuk: Indicatie of er paalbreuk is geconstateerd.
        is_aantasting: Indicatie of er aantasting is geconstateerd.
        aansluiting_status: Status van de aansluiting paal-kesp of paal-vloer.
        positionering_aansluiting_cm: Positionering van de aansluiting in cm.
        houtmonsters: Lijst van houtmonsters genomen uit deze paal.
        gebreken: Lijst van gebreken (inherited from RakBaseModel).
        opmerkingen: Eventuele opmerkingen (inherited from RakBaseModel).

    Properties (berekend):
        paalrij_nummer: Nummer van de paalrij waartoe de paal behoort.
        paal_nummer_main: Hoofdnummer van de paal.
        is_schoorpaal: Indicatie of de paal een schoorpaal is.
        n_scheuren: Aantal scheuren in de paal.
        is_ongewenste_schoorstand: Indicatie of de paal ongewenste (negatieve) schoorstand heeft.
    """

    # Te vinden in de schades en gebreken tabellen van hoofdstuk 5.
    gebreken: list[Gebrek] = []

    # Te vinden in de meettabel funderingspalen, Bijlage 3, kolom 'Paalnummer'.
    paal_nummer: str

    # Te vinden in de meettabel funderingspalen, Bijlage 3, kolommen 'diameter'.
    diameter_haaks: int | NietBeschikbaar
    diameter_parallel: int | NietBeschikbaar
    diameter_gemiddeld: int | NietBeschikbaar

    # Te vinden in de meettabel funderingspalen, Bijlage 3, kolom 'Hart-op-hart-afstanden' -> 'afstand' en 'Paal'.
    hoh_afstand_cm: int | NietBeschikbaar
    hoh_paalnummer: str

    # Te vinden in de meettabel funderingspalen, Bijlage 3, kolommen 'Schoorstand'.
    schoor_graden: int | NietBeschikbaar
    schoor_richting: SchoorStand | NietBeschikbaar

    # Te vinden in de meettabel funderingspalen, Bijlage 3, kolom 'Afstand frontwand'.
    afstand_frontwand_cm: int | NietBeschikbaar

    # Te vinden in de meettabel funderingspalen, Bijlage 3, kolommen 'Schades'.
    is_scheefstand: bool | NietBeschikbaar
    is_paalbreuk: bool | NietBeschikbaar
    is_aantasting: bool | NietBeschikbaar

    # Te vinden in de meettabel funderingspalen, Bijlage 3, kolom 'Aansluiting'.
    aansluiting_status: AansluitingStatus | OnverwachtResultaat
    positionering_aansluiting_cm: str | NietBeschikbaar

    # Te vinden in bijlage 2 en houtmonsters csv.
    # Te vinden in Bijlage 1, kolom 'Paalnummer' en 'Houtmonster'. @Sammie welke van deze twee is waar?
    houtmonsters: list[Houtmonster] = []

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> dict[str, list[Paal]]:
        """Parse piles from a Nomic dataframe, grouped by rakdeel ID."""
        fields = (
            "paal_nummer",
            "diameter_haaks",
            "diameter_parallel",
            "diameter_gemiddeld",
            "hoh_afstand_cm",
            "hoh_paalnummer",
            "schoor_graden",
            "schoor_richting",
            "afstand_frontwand_cm",
            "is_scheefstand",
            "is_paalbreuk",
            "is_aantasting",
            "aansluiting_status",
            "positionering_aansluiting_cm",
            "opmerkingen",
        )
        cls._require_nomic_columns(frame, ("rakdeel_id",) + fields)
        palen = cls._models_from_nomic_df(frame, fields)
        grouped: dict[str, list[Paal]] = {}
        for row, paal in zip(frame.to_dict(orient="records"), palen):
            rakdeel_id = cls._nomic_text(row["rakdeel_id"])
            grouped.setdefault(rakdeel_id, []).append(paal)
        return grouped

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path) -> dict[str, list[Paal]]:
        """Load palen from the Nomic CSV directory.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV files.

        Returns
        -------
        dict[str, list[Paal]]
            Palen grouped by rakdeel ID.
        """
        csv_path = csv_dir / constants.PAAL_CSV_FNAME
        return cls.from_nomic_df(read_nomic_csv(csv_path))

    @property
    def identifier(self) -> str:
        """Return a string that uniquely identifies this Paal instance."""
        return str(self.paal_nummer)

    @computed_field
    @property
    def paalrij_nummer(self) -> int:
        """Geef het nummer van de paalrij terug als string. (P1.12 -> 12)"""

        try:
            return int(self.paal_nummer.split(".")[1])
        except:
            logger.warning(f"Failed to extract main nummer from paal nummer {self.paal_nummer}")
            return None

    @computed_field
    @property
    def paal_nummer_main(self) -> int | None:
        """Geef het hoofdnummer van de paal terug als integer. (P1.12 -> 1)"""
        return int(self.paal_nummer.split(".")[0].replace("P", ""))

    @property
    def is_schoorpaal(self) -> bool:
        """Geef terug of deze paal een schoorpaal is op basis van de schoor_richting."""
        return self.schoor_richting in (SchoorStand.POSITIEF, SchoorStand.NEGATIEF)

    @computed_field
    @property
    def n_scheuren(self) -> int:
        """Geef het aantal scheuren terug dat is geconstateerd in deze paal."""
        return len([gebrek for gebrek in self.gebreken if isinstance(gebrek, Scheur)])

    @computed_field
    @property
    def is_ongewenste_schoorstand(self) -> bool | None:
        """Check of de schoor richting PNA is. Als er geen schoor richting is, return None."""

        if not self.schoor_richting:
            return None
        return self.schoor_richting is SchoorStand.NEGATIEF
