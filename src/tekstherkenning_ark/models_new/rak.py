from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from typing import TYPE_CHECKING, Self, TypeVar

import pandas as pd
from openai import AzureOpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, computed_field, field_validator, model_validator

from tekstherkenning_ark import constants
from tekstherkenning_ark.enums import MateriaalVloer, NietBeschikbaar
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models_new.base import NomicCsvMixin
from tekstherkenning_ark.models_new.boorweerstandsmeting import Boorweerstandsmeting
from tekstherkenning_ark.models_new.bovenbouw import Bovenbouw
from tekstherkenning_ark.models_new.classificatie import (
    _response_model,
    build_gebrek_collection,
    classify_gebreksomschrijving,
    classify_rakdeel,
)
from tekstherkenning_ark.models_new.gebrek import GebrekVariant
from tekstherkenning_ark.models_new.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models_new.houtmonster import Houtmonster
from tekstherkenning_ark.models_new.kesp import Kesp
from tekstherkenning_ark.models_new.nomic_csv import number, source_values, text
from tekstherkenning_ark.models_new.onderbouw import Onderbouw
from tekstherkenning_ark.models_new.onderloopsheidscherm import Onderloopsheidscherm
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.models_new.paal import Paal
from tekstherkenning_ark.models_new.rakdeel import Rakdeel
from tekstherkenning_ark.models_new.rakdeel_info import RakdeelInfo
from tekstherkenning_ark.models_new.source import SourceModel, without_computed_values
from tekstherkenning_ark.models_new.toestand_onderdeel import ToestandOnderdeel
from tekstherkenning_ark.models_new.vloer import Vloer
from tekstherkenning_ark.nomic import Nomic, NomicArtifact

logger = get_logger(__name__)
T = TypeVar("T", bound=NomicCsvMixin)
TSource = TypeVar("TSource", bound=SourceModel)

_LINKED_COLLECTIONS = (
    "rakdelen",
    "bovenbouwen",
    "onderbouwen",
    "vloeren",
    "onderloopsheidschermen",
    "palen",
    "kespen",
)

if TYPE_CHECKING:
    from tekstherkenning_ark.db import Database


class Rak(NomicCsvMixin, BaseModel):
    """A rak and its flat collections of records."""

    model_config = ConfigDict(extra="allow")

    raknaam: str | OnverwachtResultaat
    totale_lengte_m: float | OnverwachtResultaat
    opmerkingen: str = ""
    nomic_aantal_rakdelen: int | OnverwachtResultaat | None = None
    bron: str | None = None
    pagina: int | OnverwachtResultaat | None = None
    JSONValueopmerkingen: str | None = None
    rakdelen: list[Rakdeel] = Field(default_factory=list)
    rakdeel_infos: list[RakdeelInfo] = Field(default_factory=list)
    bovenbouwen: list[Bovenbouw] = Field(default_factory=list)
    onderbouwen: list[Onderbouw] = Field(default_factory=list)
    vloeren: list[Vloer] = Field(default_factory=list)
    onderloopsheidschermen: list[Onderloopsheidscherm] = Field(default_factory=list)
    palen: list[Paal] = Field(default_factory=list)
    kespen: list[Kesp] = Field(default_factory=list)
    houtmonsters: list[Houtmonster] = Field(default_factory=list)
    boorweerstandsmetingen: list[Boorweerstandsmeting] = Field(default_factory=list)
    gebreksomschrijvingen: list[GebrekOmschrijving] = Field(default_factory=list)
    gebreken: list[GebrekVariant] = Field(default_factory=list)
    toestand_onderdelen: list[ToestandOnderdeel] = Field(default_factory=list)
    onverwachte_resultaten: list[OnverwachtResultaat] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def drop_computed_values(cls, data: object) -> object:
        """Ignore computed values from serialized input."""
        return without_computed_values(cls, data)

    @model_validator(mode="after")
    def link_after_validation(self) -> Self:
        """Link the records so their computed fields can use this rak."""
        self.link_records()
        return self

    def __setattr__(self, name: str, value: object) -> None:
        """Link the records of a replaced collection to this rak."""
        super().__setattr__(name, value)
        if name in _LINKED_COLLECTIONS:
            self.link_records()

    def __deepcopy__(self, memo: dict[int, object] | None = None) -> Self:
        """Copy the rak and link the copied records to the copy."""
        rak = super().__deepcopy__(memo)
        rak.link_records()
        return rak

    def __setstate__(self, state: dict) -> None:
        """Restore a pickled rak and link its records."""
        super().__setstate__(state)
        self.link_records()

    def link_records(self) -> None:
        """Link records to this rak so their computed fields can use related records.

        Notes
        -----
        This happens automatically on construction and when a collection is assigned.
        Call it after appending a record to a collection.
        """
        for name in _LINKED_COLLECTIONS:
            for record in getattr(self, name):
                record.link_rak(self)

    @computed_field
    @property
    def aantal_rakdelen(self) -> int:
        """Return the number of rakdelen."""
        return len(self.rakdelen)

    @field_validator("rakdeel_infos")
    @classmethod
    def reconnect_rakdeel_infos(cls, values: list[RakdeelInfo], info: ValidationInfo) -> list[RakdeelInfo]:
        """Reconnect equal sources reconstructed separately during deserialization."""
        rakdelen = info.data.get("rakdelen", [])
        source_ids = {id(rakdeel) for rakdeel in rakdelen}
        for value in values:
            if id(value.rakdeel) in source_ids:
                continue
            matches = [rakdeel for rakdeel in rakdelen if value.rakdeel == rakdeel]
            if len(matches) == 1:
                value.rakdeel = matches[0]
        return values

    @field_validator("nomic_aantal_rakdelen", "pagina", mode="before")
    @classmethod
    def parse_integer_field(cls, value: object, info: ValidationInfo) -> object:
        """Parse optional integers and retain invalid values."""
        if value is None or isinstance(value, OnverwachtResultaat):
            return value
        raknaam = info.data.get("raknaam")
        if not isinstance(raknaam, str) or not raknaam.strip():
            raise ValueError("A valid raknaam is required to record an invalid value")
        if info.field_name is None:
            raise ValueError("A field name is required to parse an integer")
        return number(value, info.field_name, rak_id=raknaam, optional=True, allow_unavailable=False)

    @classmethod
    def from_nomic_df_row(cls, row: pd.Series) -> Self:
        """Create a rak from a Nomic dataframe row.

        Parameters
        ----------
        row : pandas.Series
            A row from the rakken table.

        Returns
        -------
        Self
            The parsed rak.
        """
        values = source_values(row)
        if "aantal_rakdelen" in values:
            values["nomic_aantal_rakdelen"] = values.pop("aantal_rakdelen")
        values.update(
            raknaam=text(values["raknaam"]),
            totale_lengte_m=number(
                values["totale_lengte_m"],
                "totale_lengte_m",
                rak_id=text(values["raknaam"]),
                integer=False,
                allow_unavailable=False,
            ),
            opmerkingen=text(values.get("opmerkingen")),
        )
        return cls.model_validate(values)

    @classmethod
    def from_nomic(cls, nomic: Nomic) -> Self:
        """Create a rak and its source records from Nomic artifacts.

        Parameters
        ----------
        nomic : Nomic
            A Nomic run with locally available CSV table artifacts.

        Returns
        -------
        Self
            A rak populated with source records in their original order.

        Notes
        -----
        The rakken, constructieomschrijvingen, palen, kespen,
        gebrekomschrijvingen and toestandsbepalingen tables are required.
        Other known tables are optional. Table names are matched
        case-insensitively against artifact names or CSV filenames; unknown
        tables are logged and skipped. No descriptions are classified.

        Raises
        ------
        ValueError
            If required tables are missing, table artifacts are ambiguous, or
            the rakken table does not contain exactly one named rak.
        FileNotFoundError
            If an artifact's CSV file does not exist.
        """
        required_tables = {
            constants.RAK_CSV_FNAME,
            constants.RAKDEEL_CSV_FNAME,
            constants.PAAL_CSV_FNAME,
            constants.KESP_CSV_FNAME,
            constants.GEBREK_OMSCHRIJVING_CSV_FNAME,
            constants.TOESTAND_ONDERDEEL_CSV_FNAME,
        }
        known_tables = required_tables | {
            constants.HOUTMONSTER_CSV_FNAME,
            constants.BOORWEERSTANDSMETING_CSV_FNAME,
            constants.NOMIC_DOCUMENT_CSV_FNAME,
            constants.NOMIC_SAMENVATTING_CSV_FNAME,
            constants.NOMIC_WIJZIGING_CSV_FNAME,
        }
        artifacts: dict[str, NomicArtifact] = {}
        for artifact in nomic.artifacts:
            if artifact.type != "TABLE":
                continue
            name = f"{artifact.name.strip().casefold().removesuffix('.csv')}.csv"
            filename = artifact.csv_path.name.casefold() if artifact.csv_path is not None else None
            if name in known_tables and filename in known_tables and name != filename:
                raise ValueError(f"Nomic artifact {artifact.name!r} conflicts with CSV filename {filename!r}")
            table = name if name in known_tables else filename
            if table is None or table not in known_tables:
                logger.warning(f"Ignoring unrecognized Nomic table artifact {artifact.name!r}")
                continue
            if table in artifacts:
                raise ValueError(f"Multiple Nomic artifacts found for {table!r}")
            artifacts[table] = artifact

        missing = required_tables - artifacts.keys()
        if missing:
            raise ValueError(f"Missing required Nomic table artifacts: {', '.join(sorted(missing))}")

        def read_table(name: str, model: type[T], rak_id: str | None = None) -> list[T]:
            """Load a source table through its model.

            Parameters
            ----------
            name : str
                The source table filename.
            model : type[T]
                The model used to parse the table.
            rak_id : str | None, default=None
                Owning rak identifier for records in the table.

            Returns
            -------
            list[T]
                Source records, or an empty list for an absent optional table.
            """
            artifact = artifacts.get(name)
            if artifact is None:
                return []
            frame = artifact.to_dataframe()
            if not frame.columns.is_unique:
                raise ValueError("Nomic dataframe columns must be unique")
            if rak_id is not None:
                if "rak_id" in frame.columns:
                    mismatched = (
                        frame["rak_id"].dropna().map(lambda value: bool(str(value).strip()) and str(value) != rak_id)
                    )
                    if mismatched.any():
                        raise ValueError(f"Conflicting rak_id in {name}")
                frame["rak_id"] = rak_id
            return model.from_nomic_df(frame)

        rakken = read_table(constants.RAK_CSV_FNAME, cls)
        if len(rakken) != 1:
            raise ValueError(f"Expected exactly one rak record in {constants.RAK_CSV_FNAME}")
        rak = rakken[0]
        if not isinstance(rak.raknaam, str) or not rak.raknaam.strip():
            raise ValueError(f"The raknaam in {constants.RAK_CSV_FNAME} must not be empty")

        rak.rakdelen = read_table(constants.RAKDEEL_CSV_FNAME, Rakdeel, rak.raknaam)
        rak.palen = read_table(constants.PAAL_CSV_FNAME, Paal, rak.raknaam)
        rak.kespen = read_table(constants.KESP_CSV_FNAME, Kesp, rak.raknaam)
        rak.houtmonsters = read_table(constants.HOUTMONSTER_CSV_FNAME, Houtmonster, rak.raknaam)
        rak.boorweerstandsmetingen = read_table(
            constants.BOORWEERSTANDSMETING_CSV_FNAME, Boorweerstandsmeting, rak.raknaam
        )
        rak.gebreksomschrijvingen = read_table(
            constants.GEBREK_OMSCHRIJVING_CSV_FNAME, GebrekOmschrijving, rak.raknaam
        )
        rak.toestand_onderdelen = read_table(constants.TOESTAND_ONDERDEEL_CSV_FNAME, ToestandOnderdeel, rak.raknaam)
        return rak

    def to_db(self, database: "Database | None" = None) -> None:
        """Store this rak and its records in one transaction.

        Parameters
        ----------
        database : Database | None, default=None
            Database to use; defaults to the configured database.

        Raises
        ------
        ValueError
            If the rak already exists or a record has a conflicting rak_id.
        """
        from tekstherkenning_ark.db import database as default_database
        from tekstherkenning_ark.models_new.database import write_rak

        write_rak(self, database if database is not None else default_database)

    @classmethod
    def from_db(cls, raknaam: str, database: "Database | None" = None) -> Self:
        """Load a rak and its records from the database.

        Parameters
        ----------
        raknaam : str
            Primary key of the rak.
        database : Database | None, default=None
            Database to use; defaults to the configured database.

        Returns
        -------
        Self
            The reconstructed rak.

        Raises
        ------
        LookupError
            If the rak does not exist.
        """
        from tekstherkenning_ark.db import database as default_database
        from tekstherkenning_ark.models_new.database import read_rak

        return read_rak(raknaam, database if database is not None else default_database, cls)

    def _validate_structural_records(self) -> None:
        """Reject ambiguous or inconsistent rakdelen, rakdeel info and components before any record is changed."""
        identifiers: set[str] = set()
        for rakdeel in self.rakdelen:
            if rakdeel.rak_id != self.raknaam:
                raise ValueError(f"Rakdeel has conflicting rak_id {rakdeel.rak_id!r}")
            identifier = rakdeel.rakdeel_name
            if not isinstance(identifier, str) or not identifier.strip():
                raise ValueError("A nonempty rakdeel_name is required to generate structural records")
            if identifier in identifiers:
                raise ValueError(f"Multiple rakdelen found for rakdeel_name {identifier!r}")
            identifiers.add(identifier)

        undescribed = {id(rakdeel) for rakdeel in self.rakdelen}
        for info in self.rakdeel_infos:
            info.validate_rakdeel()
            if id(info.rakdeel) not in undescribed:
                raise ValueError(
                    f"RakdeelInfo for rakdeel_name {info.rakdeel_name!r} is a duplicate or has no rakdeel"
                )
            undescribed.remove(id(info.rakdeel))

        for records in (self.bovenbouwen, self.onderbouwen, self.vloeren, self.onderloopsheidschermen):
            assigned: set[str] = set()
            for record in records:
                if record.rak_id != self.raknaam:
                    raise ValueError(f"{type(record).__name__} has conflicting rak_id {record.rak_id!r}")
                if record.rakdeel_name is None:
                    continue
                if record.rakdeel_name in assigned:
                    raise ValueError(
                        f"Multiple {type(record).__name__} records found for rakdeel_name {record.rakdeel_name!r}"
                    )
                assigned.add(record.rakdeel_name)

    def _index_by_rakdeel_name(self, records: list[TSource]) -> dict[str, TSource]:
        """Index the components assigned to a rakdeel by rakdeel_name."""
        return {record.rakdeel_name: record for record in records if record.rakdeel_name is not None}

    def _add_missing_components(self, records: list[TSource], component_type: type[TSource]) -> dict[str, TSource]:
        """Add a missing component for every rakdeel and index them by rakdeel_name."""
        components = self._index_by_rakdeel_name(records)
        for rakdeel in self.rakdelen:
            if rakdeel.rakdeel_name not in components:
                component = component_type(rak_id=rakdeel.rak_id, rakdeel_name=rakdeel.rakdeel_name)
                records.append(component)
                components[rakdeel.rakdeel_name] = component
        self.link_records()
        return components

    def generate_rakdeel_fields(self) -> None:
        """Fill missing rakdeel year and length from classified information."""
        self._validate_structural_records()
        for info in self.rakdeel_infos:
            rakdeel = info.rakdeel
            if rakdeel.bouwjaar is None and isinstance(info.bouwjaar, int):
                rakdeel.bouwjaar = info.bouwjaar
            if (rakdeel.lengte_m_omschrijving is None or rakdeel.lengte_m_omschrijving is NietBeschikbaar.LEEG) and (
                isinstance(info.lengte_rakdeel, float)
            ):
                rakdeel.lengte_m_omschrijving = info.lengte_rakdeel

    def generate_bovenbouwen(self) -> None:
        """Generate missing bovenbouwen and fill unset fields from classified information."""
        self._validate_structural_records()
        components = self._add_missing_components(self.bovenbouwen, Bovenbouw)
        for info in self.rakdeel_infos:
            component = components[info.rakdeel.rakdeel_name]
            if component.materiaal is NietBeschikbaar.LEEG and info.materiaal_bovenbouw is not NietBeschikbaar.LEEG:
                component.materiaal = info.materiaal_bovenbouw
            if component.bovenkant_deksteen_cm_tov_nap is None:
                component.bovenkant_deksteen_cm_tov_nap = info.bovenkant_deksteen_cm

    def generate_onderbouwen(self) -> None:
        """Generate missing onderbouwen and fill unset fields from classified information."""
        self._validate_structural_records()
        components = self._add_missing_components(self.onderbouwen, Onderbouw)
        for info in self.rakdeel_infos:
            component = components[info.rakdeel.rakdeel_name]
            if component.materiaal is NietBeschikbaar.LEEG and info.materiaal_onderbouw is not NietBeschikbaar.LEEG:
                component.materiaal = info.materiaal_onderbouw
            if (
                component.materiaal_fundering is NietBeschikbaar.LEEG
                and info.materiaal_fundering is not NietBeschikbaar.LEEG
            ):
                component.materiaal_fundering = info.materiaal_fundering

    def generate_vloeren(self) -> None:
        """Generate evidenced vloeren and fill unset fields from classified information."""
        self._validate_structural_records()
        components = self._index_by_rakdeel_name(self.vloeren)
        for info in self.rakdeel_infos:
            rakdeel = info.rakdeel
            component = components.get(rakdeel.rakdeel_name)
            if component is None:
                if not isinstance(info.materiaal_vloer, MateriaalVloer) and info.bovenkant_vloer_cm is None:
                    continue
                component = Vloer(
                    rak_id=rakdeel.rak_id, rakdeel_name=rakdeel.rakdeel_name, materiaal=info.materiaal_vloer
                )
                self.vloeren.append(component)
                component.link_rak(self)
            if component.materiaal is NietBeschikbaar.LEEG and info.materiaal_vloer is not NietBeschikbaar.LEEG:
                component.materiaal = info.materiaal_vloer
            if component.bovenkant_vloer_cm_tov_nap is None:
                component.bovenkant_vloer_cm_tov_nap = info.bovenkant_vloer_cm

    def generate_onderloopsheidschermen(self) -> None:
        """Generate screens only where classified information confirms their presence."""
        self._validate_structural_records()
        components = self._index_by_rakdeel_name(self.onderloopsheidschermen)
        for info in self.rakdeel_infos:
            rakdeel = info.rakdeel
            if info.onderloopsheidscherm is True and rakdeel.rakdeel_name not in components:
                self.onderloopsheidschermen.append(
                    Onderloopsheidscherm(rak_id=rakdeel.rak_id, rakdeel_name=rakdeel.rakdeel_name)
                )
        self.link_records()

    def generate_structural_components(self) -> None:
        """Generate all missing structural records from classified rakdeel information."""
        self.generate_rakdeel_fields()
        self.generate_bovenbouwen()
        self.generate_onderbouwen()
        self.generate_vloeren()
        self.generate_onderloopsheidschermen()

    def classify_gebreken(self, client: AzureOpenAI | None = None, use_cache: bool = True) -> None:
        """Classify all defect descriptions into the flat defects collection.

        Parameters
        ----------
        client : AzureOpenAI | None, default=None
            Optional client shared by the classification requests.
        use_cache : bool, default=True
            Whether to reuse cached classifications.

        Raises
        ------
        ValueError
            If the defects collection is not empty or defect types do not match.

        Notes
        -----
        Results are assigned only after every description was classified.
        A description with no defects produces no result record.
        """
        if self.gebreken:
            raise ValueError("Cannot classify gebreken while the gebreken collection is not empty")
        response_model = build_gebrek_collection()
        # Identical requests share a cache file and must not read it while another worker writes it.
        locks = {
            (description.codering, description.omschrijving): Lock() for description in self.gebreksomschrijvingen
        }

        def classify(description: GebrekOmschrijving) -> list[GebrekVariant]:
            logger.info(f"Classifying gebreksomschrijving {description.codering}")
            with locks[(description.codering, description.omschrijving)]:
                return classify_gebreksomschrijving(description, response_model, client, use_cache)

        with ThreadPoolExecutor(max_workers=constants.MAX_CONCURRENT_THREADS) as executor:
            results = list(executor.map(classify, self.gebreksomschrijvingen))
        self.gebreken = [gebrek for result in results for gebrek in result]

    def extract_rakdelen_info(self, client: AzureOpenAI | None = None, use_cache: bool = True) -> None:
        """Classify construction descriptions into the flat rakdeel info collection.

        Parameters
        ----------
        client : AzureOpenAI | None, default=None
            Optional client shared by the extraction requests.
        use_cache : bool, default=True
            Whether to reuse cached extractions.

        Raises
        ------
        ValueError
            If the info collection is not empty or a source description is invalid.

        Notes
        -----
        Results are assigned only after every rakdeel was classified.
        """
        if self.rakdeel_infos:
            raise ValueError("Cannot extract rakdeel info while the rakdeel_infos collection is not empty")
        response_model = _response_model(RakdeelInfo, {"rak_id", "rakdeel_name", "rakdeel"})
        locks = {}
        sources = []
        for rakdeel in self.rakdelen:
            if not isinstance(rakdeel.rakdeel_name, str) or not isinstance(rakdeel.omschrijving, str):
                raise ValueError("Cannot classify a rakdeel with an invalid rakdeel_name or omschrijving")
            locks[rakdeel.omschrijving] = Lock()
            sources.append((rakdeel, rakdeel.omschrijving))

        def classify(source: tuple[Rakdeel, str]) -> RakdeelInfo:
            rakdeel, description = source
            logger.info(f"Extracting info for rakdeel {rakdeel.rakdeel_name}")
            with locks[description]:
                return classify_rakdeel(rakdeel, response_model, client, use_cache)

        with ThreadPoolExecutor(max_workers=constants.MAX_CONCURRENT_THREADS) as executor:
            results = list(executor.map(classify, sources))
        self.rakdeel_infos = results
