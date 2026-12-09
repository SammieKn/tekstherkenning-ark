from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Annotated, get_args, get_origin

import pandas as pd
from openai import AzureOpenAI
from pydantic import ConfigDict, computed_field

from tekstherkenning_ark import constants
from tekstherkenning_ark.constants import DATA_DIR
from tekstherkenning_ark.export_utils import (
    NOMIC_DOCUMENT_TABLE_NAME,
    NOMIC_SAMENVATTING_TABLE_NAME,
    NOMIC_WIJZIGINGEN_TABLE_NAME,
    gebrek_rows_from_source,
    haal_rakdeel_id_en_model_pad,
    remove_collection_fields,
    remove_onverwacht_resultaat_from_table_rows,
    remove_unsafe_values_for_excel,
    waarde_naar_excel,
)
from tekstherkenning_ark.llm_classifier import GEBREK_PROMPT, _collection_of, extract_list_of_models_from_text
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models.boorweerstandsmeting import Boorweerstandsmeting
from tekstherkenning_ark.models.bovenbouw import Bovenbouw
from tekstherkenning_ark.models.gebrek import Gebrek
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving, GebrekVariant
from tekstherkenning_ark.models.gekoppeld_gebrek import GekoppeldGebrek
from tekstherkenning_ark.models.houtmonster import Houtmonster
from tekstherkenning_ark.models.kesp import Kesp
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv
from tekstherkenning_ark.models.nomic_record import NomicRecord
from tekstherkenning_ark.models.onderbouw import Onderbouw
from tekstherkenning_ark.models.paal import Paal
from tekstherkenning_ark.models.rak_base_model import RakBaseModel
from tekstherkenning_ark.models.rakdeel import Rakdeel
from tekstherkenning_ark.models.toestand_onderdeel import ToestandOnderdeel

logger = get_logger(__name__)


def _validate_gebrek_subtype_coverage() -> None:
    """Ensure the extraction response and storage field support the same defect types.

    Raises
    ------
    ValueError
        If the storage union is missing or adds a defect subtype compared with
        the response model generated from ``Gebrek``.
    """
    # Compare class identities so adding a new Gebrek subclass requires updating GebrekVariant.
    collection_model = _collection_of(Gebrek)
    collection_items = get_args(collection_model.model_fields["items"].annotation)[0]
    source_field = GebrekOmschrijving.model_fields["extracted_gebreken"].annotation
    source_list = next(arg for arg in get_args(source_field) if get_origin(arg) is list)
    source_items = get_args(source_list)[0]

    # The source annotation wraps the union in Annotated for Pydantic's discriminator.
    if get_origin(source_items) is Annotated:
        source_items = get_args(source_items)[0]
    collection_types = set(get_args(collection_items) or (collection_items,))
    source_types = set(get_args(source_items) or (source_items,))
    if collection_types != source_types:
        missing = sorted(model.__name__ for model in collection_types - source_types)
        unexpected = sorted(model.__name__ for model in source_types - collection_types)
        raise ValueError(f"Gebrek subtype mismatch: missing={missing}, unexpected={unexpected}")


class Rak(RakBaseModel):
    """Rak.

    Attributes:
        rakdelen: Lijst van rakdelen waaruit het rak is opgebouwd.
        raknaam: Naam of code van het rak.
        totale_lengte_m: Totale lengte van het rak in meters.
        unassigned_palen: Palen die niet aan een specifiek rakdeel zijn toegewezen.
        unassigned_kespen: Kespen die niet aan een specifiek rakdeel zijn toegewezen.
        unassigned_houtmonsters: Houtmonsters die niet aan een specifieke paal zijn toegewezen.
        boorweerstandsmetingen: Boorweerstandsmetingen uit de aanvullende Nomic CSV.
        nomic_document: Rijen uit de aanvullende document.csv.
        nomic_samenvattingen: Rijen uit de aanvullende samenvatting.csv.
        nomic_wijzigingen: Rijen uit de aanvullende wijzigingen.csv.
        opmerkingen: Eventuele opmerkingen (inherited from RakBaseModel).

    Properties (berekend):
        aantal_rakdelen: Totaal aantal rakdelen in dit rak.
        alle_palen: Verzameling van alle palen uit alle rakdelen.
        alle_kespen: Verzameling van alle kespen uit alle rakdelen.
        alle_houtmonsters: Verzameling van alle houtmonsters uit alle palen.
    """

    model_config = ConfigDict(
        use_enum_values=True,
    )
    # Elk rakdeel heeft een eigen constructietype.
    rakdelen: list[Rakdeel]
    # Te vinden in de rapporttitel, projectgegevens of paragraaf 2.2.1 (paspoortgegevens).
    raknaam: str
    # Te vinden in paragraaf 2.2.1 (paspoortgegevens) en/of de constructiebeschrijving (eerste zin van paragraaf 5.x).
    totale_lengte_m: float

    unassigned_palen: list[Paal] = []
    unassigned_kespen: list[Kesp] = []
    unassigned_houtmonsters: list[Houtmonster] = []
    boorweerstandsmetingen: list[Boorweerstandsmeting] = []
    nomic_document: list[NomicRecord] = []
    nomic_samenvattingen: list[NomicRecord] = []
    nomic_wijzigingen: list[NomicRecord] = []

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Rak]:
        """Create Rak metadata objects from the Nomic rak table.

        Parameters
        ----------
        frame : pandas.DataFrame
            Rows from ``rakken.csv``.

        Returns
        -------
        list[Rak]
            Rak metadata objects in source row order.
        """
        fields = ("raknaam", "totale_lengte_m", "opmerkingen")
        cls._require_nomic_columns(frame, fields)
        rakken = []
        for row in frame.to_dict(orient="records"):
            values = cls.nomic_model_values(row, fields)
            rakken.append(cls(rakdelen=[], **values))
        return rakken

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path) -> list[Rak]:
        """Load Rak records from the Nomic CSV directory.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV files.

        Returns
        -------
        list[Rak]
            Rak metadata records in source row order.
        """
        csv_path = csv_dir / constants.RAK_CSV_FNAME
        return cls.from_nomic_df(read_nomic_csv(csv_path))

    @classmethod
    def from_nomic_csvs(cls, csv_dir: Path) -> Rak:
        """Load Nomic tables through their model parsers and assemble one Rak hierarchy."""

        # Load each Nomic table through its model-specific parser.
        rak_objects = cls.from_nomic_csv(csv_dir)
        rakdelen = Rakdeel.from_nomic_csv(csv_dir)
        boorweerstandsmetingen = Boorweerstandsmeting.from_nomic_csv(csv_dir)
        palen_by_id = Paal.from_nomic_csv(csv_dir)
        kespen_by_id = Kesp.from_nomic_csv(csv_dir)
        gebrek_omschrijvingen_by_target = GebrekOmschrijving.from_nomic_csv(csv_dir)
        toestanden_by_id = ToestandOnderdeel.from_nomic_csv(csv_dir)
        houtmonsters_by_paal = Houtmonster.from_nomic_csv(csv_dir)
        nomic_document = NomicRecord.from_nomic_csv(csv_dir, constants.NOMIC_DOCUMENT_CSV_FNAME)
        nomic_samenvattingen = NomicRecord.from_nomic_csv(csv_dir, constants.NOMIC_SAMENVATTING_CSV_FNAME)
        nomic_wijzigingen = NomicRecord.from_nomic_csv(csv_dir, constants.NOMIC_WIJZIGING_CSV_FNAME)

        # Validate the Rak record and attach its optional auxiliary tables.
        if len(rak_objects) != 1:
            rak_path = csv_dir / constants.RAK_CSV_FNAME
            raise ValueError(f"Expected exactly one rak record in {rak_path}")

        rak = rak_objects[0]
        rak.boorweerstandsmetingen = boorweerstandsmetingen or []
        rak.nomic_document = nomic_document or []
        rak.nomic_samenvattingen = nomic_samenvattingen or []
        rak.nomic_wijzigingen = nomic_wijzigingen or []
        if not rak.raknaam.strip():
            raise ValueError(f"The raknaam in {csv_dir / constants.RAK_CSV_FNAME} must not be empty")

        # Initialize Rakdeel structures and index them for child assignment.
        rakdeel_by_id = {rakdeel.rakdeel_id: rakdeel for rakdeel in rakdelen}
        if len(rakdeel_by_id) != len(rakdelen):
            raise ValueError("rakdelen.csv contains duplicate rakdeel IDs")
        for rakdeel in rakdelen:
            rakdeel.bovenbouw = Bovenbouw()
            rakdeel.onderbouw = Onderbouw(palen=[], kespen=[])
        rak.rakdelen = rakdelen

        # Attach piles and crossbeams to their Rakdeel, keeping unmatched rows on Rak.
        for rakdeel_id, palen in palen_by_id.items():
            if rakdeel_id in rakdeel_by_id:
                rakdeel_by_id[rakdeel_id].onderbouw.palen = palen
            else:
                rak.unassigned_palen.extend(palen)
        for rakdeel_id, kespen in kespen_by_id.items():
            if rakdeel_id in rakdeel_by_id:
                rakdeel_by_id[rakdeel_id].onderbouw.kespen = kespen
            else:
                rak.unassigned_kespen.extend(kespen)

        # Attach wood samples to their pile, or retain them as unassigned.
        paal_by_key = {
            (rakdeel_id, paal.paal_nummer): paal for rakdeel_id, palen in palen_by_id.items() for paal in palen
        }
        for key, houtmonsters in (houtmonsters_by_paal or {}).items():
            paal = paal_by_key.get(key)
            if paal is None:
                rak.unassigned_houtmonsters.extend(houtmonsters)
            else:
                paal.houtmonsters.extend(houtmonsters)

        # Assign condition records to the matching Rakdeel and its children.
        for rakdeel_id, toestanden in toestanden_by_id.items():
            rakdeel = rakdeel_by_id.get(rakdeel_id)
            if rakdeel is None:
                rak.toestand_onderdelen.extend(toestanden)
                continue
            rakdeel.toestand_onderdelen.extend(toestanden)
            rakdeel.assign_toestandsbepalingen_to_children()

        # Source tables belong to a rakdeel; classified defects are assigned separately.
        for (rakdeel_id, _model_pad, _component_id), omschrijvingen in gebrek_omschrijvingen_by_target.items():
            rakdeel = rakdeel_by_id.get(rakdeel_id)
            if rakdeel is None:
                rak.gebreksomschrijvingen.extend(omschrijvingen)
                if rakdeel_id:
                    logger.warning(f"Gebreken refer to unknown rakdeel {rakdeel_id!r}; assigned to Rak")
                continue
            rakdeel.gebreksomschrijvingen.extend(omschrijvingen)

        return rak

    def extract_rakdelen_info(self, client: AzureOpenAI | None = None, use_cache: bool = True) -> None:
        """Extract structured description information for each Rakdeel.

        Parameters
        ----------
        client : AzureOpenAI | None, default=None
            Optional client shared by the Rakdeel extraction requests.
        use_cache : bool, default=True
            Whether to reuse cached extractions.
        """

        def extract_info(rakdeel: Rakdeel) -> None:
            """Extract structured information for one Rakdeel."""
            logger.info(f"Extracting info for rakdeel {rakdeel.rakdeel_id}")
            rakdeel.extract_info(client=client, use_cache=use_cache)

        with ThreadPoolExecutor(max_workers=constants.MAX_CONCURRENT_THREADS) as executor:
            list(executor.map(extract_info, self.rakdelen))

    def classify_gebreken(self) -> None:
        """Classify pending descriptions and route their defects within each rakdeel.

        Raises
        ------
        ValueError
            If the storage union does not cover all concrete Gebrek subtypes, or
            all descriptions have already been classified.
        """
        _validate_gebrek_subtype_coverage()
        owners = [self, *self.rakdelen]
        pending_descriptions = [
            description
            for owner in owners
            for description in owner.gebreksomschrijvingen
            if description.extracted_gebreken is None
        ]
        if not pending_descriptions:
            classified = next((description for owner in owners for description in owner.gebreksomschrijvingen), None)
            if classified is not None:
                raise ValueError(f"Gebrekomschrijving {classified.codering!r} has already been classified.")
            return

        def classify_description(description: GebrekOmschrijving) -> list[GebrekVariant]:
            """Classify one pending defect description."""
            logger.info(f"Classifying gebreksomschrijving {description.codering}")
            return extract_list_of_models_from_text(
                Gebrek,
                GEBREK_PROMPT,
                f"Codering: {description.codering}\nOmschrijving: {description.omschrijving}",
            )

        with ThreadPoolExecutor(max_workers=constants.MAX_CONCURRENT_THREADS) as executor:
            for description, extracted_gebreken in zip(
                pending_descriptions,
                executor.map(classify_description, pending_descriptions),
            ):
                description.extracted_gebreken = extracted_gebreken

        for rakdeel in self.rakdelen:
            rakdeel.assign_overige_gebreken_to_children(rakdeel.gebreksomschrijvingen)
        self.gekoppelde_gebreken = [
            GekoppeldGebrek(omschrijving=description, gebrek=gebrek)
            for description in self.gebreksomschrijvingen
            for gebrek in description.extracted_gebreken or []
        ]

    @property
    def identifier(self) -> str:
        """Return a string that uniquely identifies this Rak instance."""
        return str(self.raknaam)

    @computed_field
    @property
    def aantal_rakdelen(self) -> int:
        """Totaal aantal rakdelen in dit rak."""
        return len(self.rakdelen)

    @property
    def alle_palen(self) -> list[tuple[str, Paal]]:
        """Verzamel alle palen uit alle rakdelen.

        Returns
        -------
        list[tuple[str, Paal]]
            Lijst van tuples met (rakdeel_id, paal).
        """
        resultaat: list[tuple[str, Paal]] = []
        for rakdeel in self.rakdelen:
            for paal in rakdeel.onderbouw.palen:
                resultaat.append((rakdeel.rakdeel_id, paal))

        # Add unassigned palen
        for paal in self.unassigned_palen:
            resultaat.append(("unassigned", paal))
        return resultaat

    @property
    def alle_kespen(self) -> list[tuple[str, Kesp]]:
        """Verzamel alle kespen uit alle rakdelen.

        Returns
        -------
        list[tuple[str, Kesp]]
            Lijst van tuples met (rakdeel_id, kesp).
        """
        resultaat: list[tuple[str, Kesp]] = []
        for rakdeel in self.rakdelen:
            for kesp in rakdeel.onderbouw.kespen:
                resultaat.append((rakdeel.rakdeel_id, kesp))

        # Add unassigned kespen
        for kesp in self.unassigned_kespen:
            resultaat.append(("unassigned", kesp))
        return resultaat

    @property
    def alle_houtmonsters(self) -> list[tuple[str, Houtmonster]]:
        """Verzamel alle houtmonsters uit alle palen in alle rakdelen.

        Returns
        -------
        list[tuple[str, Houtmonster]]
            Lijst van tuples met (rakdeel_id, houtmonster).
        """
        resultaat: list[tuple[str, Houtmonster]] = []
        for rakdeel in self.rakdelen:
            for paal in rakdeel.onderbouw.palen:
                for houtmonster in paal.houtmonsters:
                    resultaat.append((rakdeel.rakdeel_id, houtmonster))

        # Add unassigned houtmonsters
        for houtmonster in self.unassigned_houtmonsters:
            resultaat.append(("unassigned", houtmonster))
        return resultaat

    def to_excel(self, export_dir: Path | None = None) -> Path:
        """Exporteer alle data van dit Rak naar een Excel-bestand.

        Maakt de volgende sheets:
        - Per gebrek-type een sheet met alle gebreken van dat type
        - Onderdeel_Aantasting: toestandsbepaling per rakdeel
        - Kespen: alle kespen met rakdeel referentie
        - Palen: alle palen met rakdeel referentie
        - Houtmonsters: alle houtmonsters met paal en rakdeel referentie
        - Boorweerstandsmetingen: alle metingen met rakdeel en paal referentie

        Parameters
        ----------
        export_dir : Path, optioneel
            Directory voor export. Standaard DATA_DIR / 'excel_exports'.

        Returns
        -------
        Path
            Pad naar het gegenereerde Excel-bestand.
        """
        if export_dir is None:
            export_dir = DATA_DIR / "excel_exports"
        export_dir.mkdir(parents=True, exist_ok=True)

        raknaam_safe = self.raknaam.replace("/", "_").replace("\\", "_") or "onbekend_rak"
        bestandsnaam = f"{raknaam_safe}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        export_pad = export_dir / bestandsnaam

        with pd.ExcelWriter(export_pad, engine="openpyxl") as writer:
            sheets_geschreven = 0

            for sheet_name, dataframe in (
                ("Rak", self._get_rak_df()),
                ("Rakdelen", self._get_rakdeel_df()),
                ("Bovenbouw", self._get_bovenbouw_df()),
                ("Onderbouw", self._get_onderbouw_df()),
            ):
                if not dataframe.empty:
                    remove_unsafe_values_for_excel(dataframe).to_excel(writer, sheet_name=sheet_name, index=False)
                    sheets_geschreven += 1

            # Sheet: Gebreken per type
            for type_naam, df in self._get_gebreken_per_type_dfs().items():
                # Zet rakdeel_id als eerste kolom
                kolommen = ["rakdeel_id"] + [k for k in df.columns if k != "rakdeel_id"]
                df = df[kolommen]
                sheet_naam = f"Gebreken_{type_naam}"[:31]  # Excel max 31 chars
                remove_unsafe_values_for_excel(df).to_excel(writer, sheet_name=sheet_naam, index=False)
                sheets_geschreven += 1

            # Sheet: Onderdeel Aantasting (hiërarchisch)
            aantasting_rows = []
            for pad, toestandonderdeel in self.alle_toestandsbepalingen:
                rakdeel_id, model_pad = haal_rakdeel_id_en_model_pad(pad)
                aantasting_rows.append(
                    {
                        "rakdeel_id": rakdeel_id,
                        "model_pad": model_pad,
                        "onderdeel": toestandonderdeel.constructie_onderdeel,
                        "aangetast": waarde_naar_excel(toestandonderdeel.aangetast),
                        **toestandonderdeel.model_dump(
                            mode="python",
                            exclude={"constructie_onderdeel", "aangetast"},
                        ),
                    }
                )

            if aantasting_rows:
                df_aantasting = pd.DataFrame(aantasting_rows)
                remove_unsafe_values_for_excel(df_aantasting).to_excel(
                    writer, sheet_name="Onderdeel_Aantasting", index=False
                )
                sheets_geschreven += 1

            # Sheet: Kespen
            kespen_rows = []
            for rakdeel_id, kesp in self.alle_kespen:
                kesp_dict = kesp.model_dump(exclude={"gebreken"})
                kesp_dict["rakdeel_id"] = rakdeel_id
                kespen_rows.append(kesp_dict)
            if kespen_rows:
                df_kespen = pd.DataFrame(kespen_rows)
                kolommen = ["rakdeel_id"] + [k for k in df_kespen.columns if k != "rakdeel_id"]
                df_kespen = df_kespen[kolommen]
                remove_unsafe_values_for_excel(df_kespen).to_excel(writer, sheet_name="Kespen", index=False)
                sheets_geschreven += 1

            # Sheet: Palen
            palen_rows = []
            for rakdeel_id, paal in self.alle_palen:
                paal_dict = paal.model_dump(exclude={"gebreken", "houtmonsters"})
                paal_dict["rakdeel_id"] = rakdeel_id
                palen_rows.append(paal_dict)
            if palen_rows:
                df_palen = pd.DataFrame(palen_rows)
                kolommen = ["rakdeel_id"] + [k for k in df_palen.columns if k != "rakdeel_id"]
                df_palen = df_palen[kolommen]
                remove_unsafe_values_for_excel(df_palen).to_excel(writer, sheet_name="Palen", index=False)
                sheets_geschreven += 1

            # Sheet: Houtmonsters
            houtmonster_rows = []
            for rakdeel_id, houtmonster in self.alle_houtmonsters:
                hm_dict = houtmonster.model_dump()
                hm_dict["rakdeel_id"] = rakdeel_id
                hm_dict["paal_nummer_ref"] = houtmonster.paal_nummer
                houtmonster_rows.append(hm_dict)
            if houtmonster_rows:
                df_houtmonsters = pd.DataFrame(houtmonster_rows)
                kolommen = ["rakdeel_id", "paal_nummer_ref"] + [
                    k for k in df_houtmonsters.columns if k not in ["rakdeel_id", "paal_nummer_ref"]
                ]
                df_houtmonsters = df_houtmonsters[kolommen]
                remove_unsafe_values_for_excel(df_houtmonsters).to_excel(
                    writer, sheet_name="Houtmonsters", index=False
                )
                sheets_geschreven += 1

            # Sheet: Boorweerstandsmetingen
            df_boorweerstandsmetingen = self._get_boorweerstandsmetingen_df()
            if not df_boorweerstandsmetingen.empty:
                remove_unsafe_values_for_excel(df_boorweerstandsmetingen).to_excel(
                    writer, sheet_name="Boorweerstandsmetingen", index=False
                )
                sheets_geschreven += 1

            for sheet_name, dataframe in (
                ("Document", self._get_nomic_document_df()),
                ("Samenvatting", self._get_nomic_samenvatting_df()),
                ("Wijzigingen", self._get_nomic_wijzigingen_df()),
            ):
                if not dataframe.empty:
                    remove_unsafe_values_for_excel(dataframe).to_excel(writer, sheet_name=sheet_name, index=False)
                    sheets_geschreven += 1

            # Fallback: als er geen data is, maak een lege info sheet
            if sheets_geschreven == 0:
                df_info = pd.DataFrame(
                    {
                        "info": [
                            f"Rak: {self.raknaam}",
                            f"Totale lengte: {self.totale_lengte_m} m",
                            f"Aantal rakdelen: {len(self.rakdelen)}",
                            "Geen gedetailleerde data beschikbaar.",
                        ]
                    }
                )
                df_info.to_excel(writer, sheet_name="Info", index=False)

        print(f"Excel geëxporteerd naar: {export_pad}")
        return export_pad

    def _get_rak_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met rak data"""

        rows = [remove_collection_fields(self.model_dump(mode="python"))]
        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_rakdeel_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met rakdeel data"""

        rows = []
        for rakdeel in self.rakdelen:
            rakdeel_row = {
                "rak_id": self.raknaam,
                **remove_collection_fields(rakdeel.model_dump(mode="python")),
            }
            rows.append(rakdeel_row)

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_houtmonsters_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met houtmonster data"""

        rows = []
        for rakdeel_id, houtmonster in self.alle_houtmonsters:
            houtmonster_row = {
                "rak_id": self.raknaam,
                "rakdeel_id": rakdeel_id,
                **remove_collection_fields(houtmonster.model_dump(mode="python")),
            }
            rows.append(houtmonster_row)

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_boorweerstandsmetingen_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met boorweerstandsmetingen."""
        rows = [
            {
                "rak_id": self.raknaam,
                **remove_collection_fields(meting.model_dump(mode="python")),
            }
            for meting in self.boorweerstandsmetingen
        ]
        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_nomic_document_df(self) -> pd.DataFrame:
        """Build a dataframe from the document.csv rows."""
        return pd.DataFrame([record.model_dump(mode="python") for record in self.nomic_document])

    def _get_nomic_samenvatting_df(self) -> pd.DataFrame:
        """Build a dataframe from the samenvatting.csv rows."""
        return pd.DataFrame([record.model_dump(mode="python") for record in self.nomic_samenvattingen])

    def _get_nomic_wijzigingen_df(self) -> pd.DataFrame:
        """Build a dataframe from the wijzigingen.csv rows."""
        return pd.DataFrame([record.model_dump(mode="python") for record in self.nomic_wijzigingen])

    def _get_palen_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met paal data"""

        rows = []
        for rakdeel in self.rakdelen:
            afstand_van_startrak_cm = rakdeel.lengte_m * 100 if isinstance(rakdeel.lengte_m, (int, float)) else None

            for paal in rakdeel.onderbouw.palen:
                paal_row = {
                    "rak_id": self.raknaam,
                    "rakdeel_id": rakdeel.rakdeel_id,
                    "afstand_van_startrak_cm": afstand_van_startrak_cm,
                    **remove_collection_fields(paal.model_dump(mode="python")),
                }
                rows.append(paal_row)

                if paal.paal_nummer_main == 1 and afstand_van_startrak_cm is not None:
                    afstand_van_startrak_cm = (
                        (afstand_van_startrak_cm + paal.hoh_afstand_cm) if paal.hoh_afstand_cm else None
                    )

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_kespen_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met kesp data"""

        rows = []
        for rakdeel_id, kesp in self.alle_kespen:
            kesp_row = {
                "rak_id": self.raknaam,
                "rakdeel_id": rakdeel_id,
                **remove_collection_fields(kesp.model_dump(mode="python")),
            }
            rows.append(kesp_row)

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_gebreken_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met gebrek data"""

        rows = self._get_gebreken_rows()
        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_gebreken_per_type_dfs(self) -> dict[str, pd.DataFrame]:
        """Genereer DataFrame tabellen per gebrek type"""

        gebreken_per_type: dict[str, list[dict]] = {}
        for row in self._get_gebreken_rows():
            gebrek_type = row["gebrek_type"]
            if not isinstance(gebrek_type, str):
                continue
            gebrek_row = {key: value for key, value in row.items() if key != "gebrek_type"}
            if gebrek_type not in gebreken_per_type:
                gebreken_per_type[gebrek_type] = []
            gebreken_per_type[gebrek_type].append(gebrek_row)

        # Converteer naar DataFrames
        gebreken_dfs = {}
        for gebrek_type, rows in gebreken_per_type.items():
            df = pd.DataFrame(rows).replace("\n", " ", regex=True)
            gebreken_dfs[gebrek_type] = df

        return gebreken_dfs

    def _get_gebreken_rows(self) -> list[dict[str, object]]:
        """Flatten assigned defects with their source text for Excel.

        Returns
        -------
        list[dict[str, object]]
            One row per linked defect, plus rows for empty classifications.

        Raises
        ------
        ValueError
            If a source description has not been classified.
        """
        rows: list[dict[str, object]] = []
        pending: list[tuple[RakBaseModel, str]] = [(self, "")]
        while pending:
            owner, prefix = pending.pop()
            path = f"{prefix}/{owner.identifier}" if prefix else owner.identifier
            rakdeel_id, model_pad = haal_rakdeel_id_en_model_pad(path)
            for gekoppeld in owner.gekoppelde_gebreken:
                source = gekoppeld.omschrijving.model_dump(exclude={"extracted_gebreken", "gebrek_type"})
                source.update(rak_id=self.raknaam, rakdeel_id=rakdeel_id, model_pad=model_pad)
                rows.extend(gebrek_rows_from_source(source, [gekoppeld.gebrek]))
            for description in owner.gebreksomschrijvingen:
                if description.extracted_gebreken is None:
                    raise ValueError(f"Gebrekomschrijving {description.codering!r} has not been classified yet.")
                if not description.extracted_gebreken:
                    source = description.model_dump(exclude={"extracted_gebreken", "gebrek_type"})
                    source.update(rak_id=self.raknaam, rakdeel_id=rakdeel_id, model_pad=model_pad)
                    rows.extend(gebrek_rows_from_source(source, []))
            pending.extend((child, path) for child in reversed(owner.children))
        return rows

    def _get_toestandsbepalingen_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met toestandsbepalingen data"""

        rows = []
        for pad, toestandonderdeel in self.alle_toestandsbepalingen:
            rakdeel_id, model_pad = haal_rakdeel_id_en_model_pad(pad)
            row = {
                "rak_id": self.raknaam,
                "rakdeel_id": rakdeel_id,
                "model_pad": model_pad,
                "onderdeel": toestandonderdeel.constructie_onderdeel,
                "aangetast": waarde_naar_excel(toestandonderdeel.aangetast),
                **toestandonderdeel.model_dump(mode="python", exclude={"constructie_onderdeel", "aangetast"}),
            }
            rows.append(row)

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_onverwacht_resultaten_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met onverwacht resultaat data"""

        rows = []
        for pad, onverwacht in self.alle_onverwachte_resultaten:
            rakdeel_id, model_pad = haal_rakdeel_id_en_model_pad(pad)
            row = {
                "rak_id": self.raknaam,
                "rakdeel_id": rakdeel_id,
                "model_pad": model_pad,
                **remove_collection_fields(onverwacht.model_dump(mode="python")),
            }
            rows.append(row)

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_onderbouw_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met onderbouw data"""

        rows = []
        for rakdeel in self.rakdelen:
            onderbouw_row = {
                "rak_id": self.raknaam,
                "rakdeel_id": rakdeel.rakdeel_id,
                **remove_collection_fields(rakdeel.onderbouw.model_dump(mode="python")),
            }
            rows.append(onderbouw_row)

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)

    def _get_bovenbouw_df(self) -> pd.DataFrame:
        """Genereer een DataFrame tabel met bovenbouw data"""

        rows = []
        for rakdeel in self.rakdelen:
            bovenbouw_row = {
                "rak_id": self.raknaam,
                "rakdeel_id": rakdeel.rakdeel_id,
                **remove_collection_fields(rakdeel.bovenbouw.model_dump(mode="python")),
            }
            rows.append(bovenbouw_row)

        rows = remove_onverwacht_resultaat_from_table_rows(rows)
        return pd.DataFrame(rows).replace("\n", " ", regex=True)
