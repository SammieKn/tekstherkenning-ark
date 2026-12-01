from __future__ import annotations

from collections.abc import Iterator
from typing import Literal, TypeAlias, Union

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, computed_field
from pydantic.json_schema import SkipJsonSchema

from tekstherkenning_ark import constants
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.llm.llmclassifier import LLMClassifier
from tekstherkenning_ark.utils import get_kesp_id, get_paal_id


def _literal_tag_schema(schema: dict[str, object]) -> None:
    """Express a Pydantic Literal tag as a supported JSON Schema enum."""
    value = schema.pop("const")
    schema.pop("default", None)
    schema["enum"] = [value]


def _remove_schema_defaults(schema: dict[str, object]) -> None:
    """Remove Pydantic defaults from the strict schema sent to Azure."""

    def visit(value: object) -> None:
        if isinstance(value, dict):
            value.pop("default", None)
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(schema)


def _measurement_description(description: str) -> str:
    """Include the meanings of supported missing-value markers in extraction guidance."""
    return (
        f"{description} Gebruik '' als de waarde niet vermeld is, 'NVT' als deze niet van toepassing is, "
        "en 'NM' als deze niet meetbaar is."
    )


def _nomic_gebrek_rows(frame: pd.DataFrame) -> Iterator[tuple[tuple[str, str, str], dict]]:
    """Yield Nomic defect rows with their hierarchy routing keys."""
    columns = ("rakdeel_id", "model_pad", "codering", "omschrijving", "figuurnummer")
    missing_columns = set(columns) - set(frame.columns)
    if missing_columns:
        raise ValueError(f"gebrekomschrijvingen.csv is missing required columns: {', '.join(sorted(missing_columns))}")

    def value_as_text(value: object) -> str:
        return "" if value is None or pd.isna(value) else str(value)

    for row in frame.to_dict(orient="records"):
        codering = value_as_text(row["codering"])
        model_pad = value_as_text(row["model_pad"]).strip().lower().strip("/")
        component_id = ""
        if model_pad == "onderbouw/palen":
            component_id = get_paal_id(codering) or ""
        elif model_pad == "onderbouw/kespen":
            component_id = get_kesp_id(codering) or ""
        key = (value_as_text(row["rakdeel_id"]).strip(), model_pad, component_id)
        yield key, row


class GebrekOmschrijving(BaseModel):
    """Een oorspronkelijke Nomic-rij met een gebrekomschrijving.

    Attributes
    ----------
    rak_id : str
        Identificatie van het rak.
    rakdeel_id : str
        Identificatie van het rakdeel.
    model_pad : str
        Locatie van het onderdeel in de modelhiërarchie.
    codering : str
        Codering van de gebrekomschrijving.
    omschrijving : str
        Oorspronkelijke beschrijving van één of meer gebreken.
    figuurnummer : str
        Figuurnummers uit de bron.
    bron_rij : str
        Oorspronkelijke rij uit de brontabel.
    bron : str
        Verwijzing naar de bron.
    pagina : int | str | None
        Paginanummer uit de bron, indien beschikbaar.
    """

    model_config = ConfigDict(extra="allow")

    rak_id: str = ""
    rakdeel_id: str
    model_pad: str
    codering: str
    omschrijving: str
    figuurnummer: str
    bron_rij: str = ""
    bron: str = ""
    pagina: int | str | None = None

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> dict[tuple[str, str, str], list[GebrekOmschrijving]]:
        """Parse source rows and group them by rakdeel, model path and component.

        Parameters
        ----------
        frame : pandas.DataFrame
            Rows from ``gebrekomschrijvingen.csv``.

        Returns
        -------
        dict[tuple[str, str, str], list[GebrekOmschrijving]]
            Original descriptions grouped by hierarchy routing key.
        """
        grouped: dict[tuple[str, str, str], list[GebrekOmschrijving]] = {}
        text_fields = (
            "rak_id",
            "rakdeel_id",
            "model_pad",
            "codering",
            "omschrijving",
            "figuurnummer",
            "bron_rij",
            "bron",
        )
        for key, row in _nomic_gebrek_rows(frame):
            values = dict(row)
            for field in text_fields:
                value = values.get(field)
                values[field] = "" if value is None or pd.isna(value) else str(value)
            if "pagina" in values and pd.isna(values["pagina"]):
                values["pagina"] = None
            grouped.setdefault(key, []).append(cls(**values))
        return grouped


class Gebrek(BaseModel):
    """Compatibility model for an unclassified defect handled by the legacy classifier.

    New classification results use one of the independently defined typed models below.
    """

    model_config = ConfigDict(extra="allow")

    type: Literal["niet_geclassificeerd"] = Field(
        default="niet_geclassificeerd",
        description="Compatibility tag for an unclassified legacy defect.",
    )
    codering: str = Field(description="Codering van het gebrek.")
    omschrijving: str = Field(description="Oorspronkelijke omschrijving van het gebrek.")
    figuurnummer: str | NietBeschikbaar = Field(description="Figuurnummer behorend bij het gebrek.")

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__

    def _values_for_classification(self) -> dict[str, object]:
        """Return only the source provenance fields copied to classified defects."""
        return {
            "codering": self.codering,
            "omschrijving": self.omschrijving,
            "figuurnummer": self.figuurnummer,
        }

    @staticmethod
    async def classify_gebrek(gebrek: Gebrek) -> list[GebrekModel]:
        """Classify a source description into one or more typed defects."""
        prompt_path = constants.DATA_DIR / "prompts" / "gebrek_classificatie.md"
        collection = await LLMClassifier.classificeer_model(
            GebrekCollection,
            prompt_path.read_text(encoding="utf-8"),
            gebrek.omschrijving,
        )
        provenance = gebrek._values_for_classification()
        if not collection.gebreken:
            return [OnbekendGebrek(**provenance, reden="Geen gebrektype uit het uitvoerschema herkend.")]
        return [item.model_copy(update=provenance) for item in collection.gebreken]


class Scheur(BaseModel):
    """Model voor een scheur.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters. Te vinden in de omschrijving
        van de gebrekentabel, bijv. "Op X meter vanaf start rak...".
    lengte_cm : float | NietBeschikbaar
        Lengte van de scheur in centimeters. Te vinden in de omschrijving
        van de gebrekentabel.
    scheurwijdte_mm : float | NietBeschikbaar
        Maximale scheurwijdte in millimeters. Te vinden in de omschrijving
        van de gebrekentabel, vaak als 'SW'.
    """

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["scheur"] = Field(
        default="scheur",
        description="Type tag voor een algemene scheur.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Afstand vanaf het startrak in meters; zoek naar 'vanaf start rak' of 'vanaf startrak'."
        ),
    )
    lengte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Lengte van de scheur in centimeters."),
    )
    scheurwijdte_mm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Maximale scheurwijdte in millimeters, vaak aangeduid als SW."),
    )

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class ScheurMetselwerk(BaseModel):
    """Model voor een scheur in metselwerk.

    Attributes
    ----------
    afstand_van_waterlijn_cm : float | NietBeschikbaar
        Afstand van de waterlijn in centimeters.
    afstand_van_deksloof_cm : float | NietBeschikbaar
        Afstand van de deksloof in centimeters.
    is_inprikbaar : bool | NietBeschikbaar
        Indicatie of de scheur inprikbaar is.
    orientatie : Literal["verticaal", "horizontaal", "diagonaal"] | NietBeschikbaar
        Oriëntatie van de scheur.
    """

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["scheur_metselwerk"] = Field(
        default="scheur_metselwerk",
        description="Type tag voor een scheur in metselwerk.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Afstand vanaf het startrak in meters; zoek naar 'vanaf start rak' of 'vanaf startrak'."
        ),
    )
    lengte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Lengte van de scheur in cm."),
    )
    scheurwijdte_mm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Maximale scheurwijdte in millimeters, vaak aangeduid als SW."),
    )
    afstand_van_waterlijn_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Afstand van de waterlijn in centimeters; zoek naar 'waterlijn' of 'WL'."
        ),
    )
    afstand_van_deksloof_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Afstand van de deksloof in centimeters; zoek naar 'deksloof'."),
    )
    is_inprikbaar: bool | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Of de scheur inprikbaar is; zoek naar 'inprikbaar'."),
    )
    orientatie: Literal["verticaal", "horizontaal", "diagonaal"] | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Oriëntatie van de scheur: verticaal, horizontaal of diagonaal."),
    )

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class ScheurHout(BaseModel):
    """Model voor een scheur in hout.

    Attributes
    ----------
    diepte_cm : float | NietBeschikbaar
        Diepte van de scheur in centimeters.
    orientatie : Literal["verticaal", "horizontaal"] | NietBeschikbaar
        Oriëntatie van de scheur.
    """

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["scheur_hout"] = Field(
        default="scheur_hout",
        description="Type tag voor een scheur in hout.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Afstand vanaf het startrak in meters; zoek naar 'vanaf start rak' of 'vanaf startrak'."
        ),
    )
    lengte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Lengte van de scheur in cm."),
    )
    scheurwijdte_mm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Maximale scheurwijdte in millimeters, vaak aangeduid als SW."),
    )
    diepte_cm: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Diepte van de scheur in hout in centimeters."),
    )
    orientatie: Literal["verticaal", "horizontaal"] | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Oriëntatie van de scheur: verticaal of horizontaal."),
    )

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class GrondVoerendGat(BaseModel):
    """Model voor een grondvoerend gat achter het metselwerk.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    breedte_cm : int | NietBeschikbaar
        Breedte van het gat in centimeters.
    hoogte_cm : int | NietBeschikbaar
        Hoogte van het gat in centimeters.
    diepte_cm : int | NietBeschikbaar
        Diepte van het gat in centimeters.
    """

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["grondvoerend_gat"] = Field(
        default="grondvoerend_gat",
        description="Type tag voor een grondvoerend gat achter het metselwerk.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Afstand vanaf het startrak in meters; zoek naar 'vanaf start rak' of 'meter'."
        ),
    )
    breedte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Breedte van het gat in centimeters; zoek naar 'breedte', 'b' of 'b x h x d'."
        ),
    )
    hoogte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Hoogte van het gat in centimeters; zoek naar 'hoogte', 'h' of 'b x h x d'."
        ),
    )
    diepte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Diepte van het gat in centimeters; zoek naar 'diepte', 'd' of 'b x h x d'."
        ),
    )

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class BuikInWand(BaseModel):
    """Model voor een buik in wand.

    Attributes
    ----------
    start_buik_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen startafstand van het startrak in meters.
    eind_buik_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen eindafstand van het startrak in meters.
    lengte_buik_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen lengte van de buik in meters.
    uitbuiking_cm : int | NietBeschikbaar
        Mate van uitbuiging in centimeters. Te vinden in de omschrijving
        van de gebrekentabel.
    start_buik_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het begin van de buik.
        Wordt afgeleid als niet direct beschikbaar.
    eind_buik_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het einde van de buik.
        Wordt afgeleid als niet direct beschikbaar.
    lengte_buik_m : float | NietBeschikbaar
        Lengte van de buik in meters. Wordt afgeleid als niet direct beschikbaar.
    """

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["buik_in_wand"] = Field(
        default="buik_in_wand",
        description="Type tag voor een buik in de wand.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    start_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Afstand vanaf het startrak in meters waar de buik begint."),
    )
    eind_buik_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Afstand vanaf het startrak in meters waar de buik eindigt."),
    )
    lengte_buik_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Lengte van de buik in meters."),
    )
    uitbuiking_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Mate van uitbuiging in centimeters."),
    )

    @computed_field
    @property
    def start_buik_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van de start van de buik."""

        if isinstance(self.start_buik_van_startrak_m_ingevuld, float):
            return self.start_buik_van_startrak_m_ingevuld

        if isinstance(self.eind_buik_van_startrak_m_ingevuld, float) and isinstance(
            self.lengte_buik_m_ingevuld, float
        ):
            return self.eind_buik_van_startrak_m_ingevuld - self.lengte_buik_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def eind_buik_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van het eind van de buik."""

        if isinstance(self.eind_buik_van_startrak_m_ingevuld, float):
            return self.eind_buik_van_startrak_m_ingevuld

        if isinstance(self.start_buik_van_startrak_m_ingevuld, float) and isinstance(
            self.lengte_buik_m_ingevuld, float
        ):
            return self.start_buik_van_startrak_m_ingevuld + self.lengte_buik_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def lengte_buik_m(self) -> float | NietBeschikbaar:
        """Lengte van de buik in meters. Wordt afgeleid van de start en eind van de buik."""

        if isinstance(self.lengte_buik_m_ingevuld, float):
            return self.lengte_buik_m_ingevuld

        if isinstance(self.start_buik_van_startrak_m_ingevuld, float) and isinstance(
            self.eind_buik_van_startrak_m_ingevuld, float
        ):
            return self.eind_buik_van_startrak_m_ingevuld - self.start_buik_van_startrak_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class Scheefstand(BaseModel):
    """Model voor scheefstand.

    Attributes
    ----------
    start_scheefstand_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen startafstand van het startrak in meters.
    eind_scheefstand_van_startrak_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen eindafstand van het startrak in meters.
    lengte_scheefstand_m_ingevuld : float | NietBeschikbaar
        Direct uitgelezen lengte van de scheefstand in meters.
    hoek_graden : int | NietBeschikbaar
        Hoek van de scheefstand in graden. Te vinden in de omschrijving
        van de gebrekentabel indien vermeld.
    start_scheefstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het begin van de scheefstand.
        Wordt afgeleid als niet direct beschikbaar.
    eind_scheefstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters bij het einde van de scheefstand.
        Wordt afgeleid als niet direct beschikbaar.
    lengte_scheefstand_m : float | NietBeschikbaar
        Lengte van de scheefstand in meters. Wordt afgeleid als niet direct beschikbaar.
    """

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["scheefstand"] = Field(
        default="scheefstand",
        description="Type tag voor scheefstand.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    start_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Afstand vanaf het startrak in meters waar de scheefstand begint."),
    )
    eind_scheefstand_van_startrak_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Afstand vanaf het startrak in meters waar de scheefstand eindigt."),
    )
    lengte_scheefstand_m_ingevuld: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Lengte van de scheefstand in meters."),
    )
    hoek_graden: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Hoek van de scheefstand in graden."),
    )

    @computed_field
    @property
    def start_scheefstand_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van de start van de scheefstand."""

        if isinstance(self.start_scheefstand_van_startrak_m_ingevuld, float):
            return self.start_scheefstand_van_startrak_m_ingevuld

        if isinstance(self.eind_scheefstand_van_startrak_m_ingevuld, float) and isinstance(
            self.lengte_scheefstand_m_ingevuld, float
        ):
            return self.eind_scheefstand_van_startrak_m_ingevuld - self.lengte_scheefstand_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def eind_scheefstand_van_startrak_m(self) -> float | NietBeschikbaar:
        """Afstand van het startrak in meters. Wordt afgeleid van het eind van de scheefstand."""

        if isinstance(self.eind_scheefstand_van_startrak_m_ingevuld, float):
            return self.eind_scheefstand_van_startrak_m_ingevuld

        if isinstance(self.start_scheefstand_van_startrak_m_ingevuld, float) and isinstance(
            self.lengte_scheefstand_m_ingevuld, float
        ):
            return self.start_scheefstand_van_startrak_m_ingevuld + self.lengte_scheefstand_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def lengte_scheefstand_m(self) -> float | NietBeschikbaar:
        """Lengte van de scheefstand in meters. Wordt afgeleid van de start en eind van de scheefstand."""

        if isinstance(self.lengte_scheefstand_m_ingevuld, float):
            return self.lengte_scheefstand_m_ingevuld

        if isinstance(self.start_scheefstand_van_startrak_m_ingevuld, float) and isinstance(
            self.eind_scheefstand_van_startrak_m_ingevuld, float
        ):
            return self.eind_scheefstand_van_startrak_m_ingevuld - self.start_scheefstand_van_startrak_m_ingevuld

        return NietBeschikbaar.LEEG

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class LokaalVerdwenenMetselwerk(BaseModel):
    """Model voor lokaal verdwenen metselwerk.

    Attributes
    ----------
    afstand_van_startrak_m : float | NietBeschikbaar
        Afstand van het startrak in meters.
    breedte_cm : int | NietBeschikbaar
        Breedte van het verdwenen metselwerk in centimeters.
    hoogte_cm : int | NietBeschikbaar
        Hoogte van het verdwenen metselwerk in centimeters.
    diepte_cm : int | NietBeschikbaar
        Diepte van het verdwenen metselwerk in centimeters.
    """

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["lokaal_verdwenen_metselwerk"] = Field(
        default="lokaal_verdwenen_metselwerk",
        description="Type tag voor lokaal verdwenen metselwerk zonder expliciete grondvoerende werking.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    afstand_van_startrak_m: float | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description(
            "Afstand vanaf het startrak in meters; zoek naar 'vanaf start rak' of 'meter'."
        ),
    )
    breedte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Breedte van het verdwenen metselwerk in centimeters."),
    )
    hoogte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Hoogte van het verdwenen metselwerk in centimeters."),
    )
    diepte_cm: int | NietBeschikbaar = Field(
        default=NietBeschikbaar.LEEG,
        description=_measurement_description("Diepte van het verdwenen metselwerk in centimeters."),
    )

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class OnderloopsheidschermBeschadigd(BaseModel):
    """Model voor een onderloopsheidscherm."""

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["onderloopsheidscherm_beschadigd"] = Field(
        default="onderloopsheidscherm_beschadigd",
        description="Type tag voor schade aan een onderloopsheidscherm.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    is_beschadigd: bool = Field(
        default=True,
        description="Geeft aan dat in de omschrijving schade aan het onderloopsheidscherm is vastgesteld.",
    )

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


class OnbekendGebrek(BaseModel):
    """Fallback model when no supported defect type can be assigned."""

    model_config = ConfigDict(extra="ignore", json_schema_extra=_remove_schema_defaults)

    type: Literal["onbekend"] = Field(
        default="onbekend",
        description="Type tag voor een onbekend gebrek.",
        json_schema_extra=_literal_tag_schema,
    )
    codering: SkipJsonSchema[str] = Field(default="", description="Broncodering van het gebrek.")
    omschrijving: SkipJsonSchema[str] = Field(default="", description="Oorspronkelijke bronomschrijving.")
    figuurnummer: SkipJsonSchema[str | NietBeschikbaar] = Field(default="", description="Figuurnummer uit de bron.")
    reden: str = Field(description="Korte reden waarom geen ondersteund gebrekstype kon worden toegewezen.")

    @computed_field
    @property
    def gebrek_type(self) -> str:
        return self.__class__.__name__


GebrekCollectionItem: TypeAlias = Union[
    Scheur,
    ScheurMetselwerk,
    ScheurHout,
    GrondVoerendGat,
    BuikInWand,
    Scheefstand,
    LokaalVerdwenenMetselwerk,
    OnderloopsheidschermBeschadigd,
    OnbekendGebrek,
]
GebrekModel: TypeAlias = Union[Gebrek, GebrekCollectionItem]
ScheurType: TypeAlias = Union[Scheur, ScheurMetselwerk, ScheurHout]
GEBREK_MODEL_TYPES = (
    Gebrek,
    Scheur,
    ScheurMetselwerk,
    ScheurHout,
    GrondVoerendGat,
    BuikInWand,
    Scheefstand,
    LokaalVerdwenenMetselwerk,
    OnderloopsheidschermBeschadigd,
    OnbekendGebrek,
)
SCHEUR_TYPES = (Scheur, ScheurMetselwerk, ScheurHout)


class GebrekCollection(BaseModel):
    """Response-format wrapper for a heterogeneous list of classified defects."""

    model_config = ConfigDict(extra="forbid", json_schema_extra=_remove_schema_defaults)

    gebreken: list[GebrekCollectionItem] = Field(
        description="Alle afzonderlijke gebreken uit de omschrijving, met één object per verschillend gebrek."
    )
