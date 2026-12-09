from __future__ import annotations

from pathlib import Path
from typing import TypeVar

import pandas as pd
from openai import AzureOpenAI
from pydantic import Field, computed_field

from tekstherkenning_ark import constants
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.llm_classifier import RAKDEEL_PROMPT, extract_model_from_text
from tekstherkenning_ark.logger import get_logger
from tekstherkenning_ark.models.bovenbouw import Bovenbouw
from tekstherkenning_ark.models.gebrek import (
    BuikInWand,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    OnbekendGebrek,
    OnderloopsheidschermBeschadigd,
    Scheefstand,
    Scheur,
    ScheurHout,
    VloerBeschadigd,
)
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving, GebrekVariant
from tekstherkenning_ark.models.gekoppeld_gebrek import GekoppeldGebrek
from tekstherkenning_ark.models.kesp import Kesp
from tekstherkenning_ark.models.nomic_csv import read_nomic_csv
from tekstherkenning_ark.models.onderbouw import Onderbouw
from tekstherkenning_ark.models.onderloopsheidscherm import Onderloopsheidscherm
from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaat, OnverwachtResultaatType
from tekstherkenning_ark.models.paal import Paal
from tekstherkenning_ark.models.rak_base_model import RakBaseModel, T_Gebrek
from tekstherkenning_ark.models.rakdeel_info import RakdeelInfo
from tekstherkenning_ark.models.toestand_onderdeel import ToestandOnderdeel
from tekstherkenning_ark.models.vloer import Vloer
from tekstherkenning_ark.utils import get_kesp_id, get_paal_id

logger = get_logger(__name__)

T = TypeVar("T", Paal, Kesp)


class Rakdeel(RakBaseModel):
    """Rakdeel.

    Attributes:
        rakdeel_id: Unieke identificatie van het rakdeel.
        omschrijving: Tekstuele omschrijving van het rakdeel.
        lengte_m_omschrijving: Lengte van het rakdeel in meters uitgelezen uit de omschrijving.
        bouwjaar: Bouwjaar van het rakdeel.
        bovenbouw: Object met alle eigenschappen van de bovenbouw van het rakdeel.
        onderbouw: Object met alle eigenschappen van de onderbouw van het rakdeel.
        gebreken: Lijst van gebreken (inherited from RakBaseModel).
        opmerkingen: Eventuele opmerkingen (inherited from RakBaseModel).

    Properties (berekend):
        alle_onverwachte_resultaten: Lijst van alle onverwachte resultaten in dit rakdeel en onderliggende objecten.
        alle_gebreken: Lijst van alle gebreken in dit rakdeel en onderliggende objecten.
        percentage_niet_functionerend_schuifhout: Percentage opsluitklossen dat aangetast is.
        vijf_slechte_kespen_naast_elkaar: Indicatie of er 5 aangetaste kespen naast elkaar staan.
        lengte_m: Lengte van het rakdeel in meters (uit omschrijving of afgeleid).
        lengte_m_afgeleid: Lengte afgeleid uit de paalafstanden.
        aantal_scheuren_per_meter: Scheur-dichtheid per meter.
    """

    # Te vinden in paragraaf 5.x, kopregel of inhoudsopgave.
    rakdeel_id: str

    # De constructie omschrijving
    omschrijving: str = ""

    extracted_info: RakdeelInfo | None = None

    # Te vinden in paragraaf 5.x, eerste zin.
    lengte_m_omschrijving: float | NietBeschikbaar | None = None

    # Te vinden in paragraaf 5.1 of af te leiden uit de constructiebeschrijving.
    bouwjaar: int | None = None

    bovenbouw: Bovenbouw = Field(default_factory=Bovenbouw)
    onderbouw: Onderbouw = Field(default_factory=lambda: Onderbouw(palen=[], kespen=[]))

    @classmethod
    def from_nomic_df(cls, frame: pd.DataFrame) -> list[Rakdeel]:
        """Create rakdelen from their Nomic dataframe rows.

        Parameters
        ----------
        frame : pandas.DataFrame
            Rakdeel rows from the Nomic export.

        Returns
        -------
        list[Rakdeel]
            Rakdelen in source row order.
        """
        fields = ("omschrijving",)
        cls._require_nomic_columns(frame, ("rakdeel_id",) + fields)
        rakdelen = []
        for row in frame.to_dict(orient="records"):
            rakdeel_id = cls._nomic_text(row["rakdeel_id"])
            if not rakdeel_id:
                raise ValueError("A Nomic rakdeel row has no rakdeel_id")
            rakdelen.append(
                cls(
                    rakdeel_id=rakdeel_id,
                    **cls.nomic_model_values(row, fields),
                )
            )
        return rakdelen

    @classmethod
    def from_nomic_csv(cls, csv_dir: Path) -> list[Rakdeel]:
        """Load rakdelen from the Nomic CSV directory.

        Parameters
        ----------
        csv_dir : Path
            Directory containing the Nomic CSV files.

        Returns
        -------
        list[Rakdeel]
            Rakdelen in source row order.
        """
        csv_path = csv_dir / constants.RAKDEEL_CSV_FNAME
        return cls.from_nomic_df(read_nomic_csv(csv_path))

    @property
    def identifier(self) -> str:
        """Return a string that uniquely identifies this Rakdeel instance."""
        return str(self.rakdeel_id)

    def extract_info(self, client: AzureOpenAI | None = None, use_cache: bool = True) -> RakdeelInfo:
        """Extract and apply structured information from this Rakdeel's description.

        Parameters
        ----------
        client : AzureOpenAI | None, default=None
            Optional client for uncached model requests.
        use_cache : bool, default=True
            Whether to reuse a cached extraction.

        Returns
        -------
        RakdeelInfo
            Extracted information stored on this Rakdeel.

        Notes
        -----
        Existing values and component observations take precedence over extracted values.
        """
        self.extracted_info = extract_model_from_text(
            RakdeelInfo,
            RAKDEEL_PROMPT,
            self.omschrijving,
            client=client,
            use_cache=use_cache,
        )
        self._apply_description(self.extracted_info)
        return self.extracted_info

    def _apply_description(self, description: RakdeelInfo) -> None:
        """Fill missing fields from the extracted description.

        Parameters
        ----------
        description : RakdeelInfo
            Values extracted from the Rakdeel description.
        """
        if self.bouwjaar is None and isinstance(description.bouwjaar, int):
            self.bouwjaar = description.bouwjaar
        if (self.lengte_m_omschrijving is None or self.lengte_m_omschrijving is NietBeschikbaar.LEEG) and isinstance(
            description.lengte_rakdeel, (float, int)
        ):
            self.lengte_m_omschrijving = float(description.lengte_rakdeel)

        if (
            self.onderbouw.materiaal is NietBeschikbaar.LEEG
            and description.materiaal_onderbouw is not NietBeschikbaar.LEEG
        ):
            self.onderbouw.materiaal = description.materiaal_onderbouw
        if (
            self.onderbouw.materiaal_fundering is NietBeschikbaar.LEEG
            and description.materiaal_fundering is not NietBeschikbaar.LEEG
        ):
            self.onderbouw.materiaal_fundering = description.materiaal_fundering
        if (
            self.bovenbouw.materiaal is NietBeschikbaar.LEEG
            and description.materiaal_bovenbouw is not NietBeschikbaar.LEEG
        ):
            self.bovenbouw.materiaal = description.materiaal_bovenbouw
        if self.bovenbouw.bovenkant_deksteen_cm_tov_nap is None and description.bovenkant_deksteen_cm is not None:
            self.bovenbouw.bovenkant_deksteen_cm_tov_nap = description.bovenkant_deksteen_cm

        extracted_vloer = Vloer.from_rakdeel_omschrijving(description)
        vloer = self.onderbouw.vloer
        if not isinstance(vloer, Vloer):
            raise ValueError(f"Cannot apply description to invalid vloer in rakdeel {self.rakdeel_id!r}: {vloer!r}")
        if vloer.materiaal is NietBeschikbaar.LEEG and extracted_vloer.materiaal is not NietBeschikbaar.LEEG:
            vloer.materiaal = extracted_vloer.materiaal
        if vloer.bovenkant_vloer_cm_tov_nap is None and extracted_vloer.bovenkant_vloer_cm_tov_nap is not None:
            vloer.bovenkant_vloer_cm_tov_nap = extracted_vloer.bovenkant_vloer_cm_tov_nap

        if self.onderbouw.onderloopsheidscherm is None:
            self.onderbouw.onderloopsheidscherm = Onderloopsheidscherm.from_rakdeel_omschrijving(description)

    @computed_field
    @property
    def alle_onverwachte_resultaten(self) -> list[tuple[str, OnverwachtResultaat]]:
        return super().alle_onverwachte_resultaten

    @computed_field
    @property
    def alle_gebreken(self) -> list[tuple[str, T_Gebrek]]:
        return super().alle_gebreken

    @computed_field
    @property
    def percentage_niet_functionerend_schuifhout(self) -> float | OnverwachtResultaat | None:
        """Percentage van het schuifhout dat niet functioneert,
        afgeleid van de opsluitklossen bij de kespen in de onderbouw."""

        if not self.onderbouw.kespen:
            return None

        if any(
            isinstance(k.is_opsluitklos_aangetast, OnverwachtResultaat)
            or isinstance(k.is_opsluitklos_aanwezig, OnverwachtResultaat)
            for k in self.onderbouw.kespen
        ):
            return OnverwachtResultaat(
                waarde="Onduidelijke staat van opsluitklossen in kesp data, kan percentage niet functionerend schuifhout niet betrouwbaar berekenen",
                onverwacht_resultaat_type=OnverwachtResultaatType.ONDERLIGGENDE_DATA_INCORRECT,
            )

        inconsistente_kespen = [
            k for k in self.onderbouw.kespen if k.is_opsluitklos_aangetast and not k.is_opsluitklos_aanwezig
        ]

        if any(inconsistente_kespen):
            kespen_ids = ", ".join(k.kesp_nummer for k in inconsistente_kespen)
            return OnverwachtResultaat(
                waarde=f"Tegenstrijdige data in kespen {kespen_ids}: opsluitklos is aangetast maar ook niet aanwezig. Kan percentage niet functionerend schuifhout niet betrouwbaar berekenen",
                onverwacht_resultaat_type=OnverwachtResultaatType.ONDERLIGGENDE_DATA_INCORRECT,
            )

        n_opsluitklos = sum(bool(k.is_opsluitklos_aanwezig) for k in self.onderbouw.kespen)

        if n_opsluitklos == 0:
            return None

        n_opsluitklos_aangetast = sum(
            bool(k.is_opsluitklos_aangetast and k.is_opsluitklos_aanwezig) for k in self.onderbouw.kespen
        )

        return (n_opsluitklos_aangetast / n_opsluitklos) * 100

    @computed_field
    @property
    def vijf_slechte_kespen_naast_elkaar(self) -> bool:
        """Check of er 5 aangetaste kespen naast elkaar staan in het rak.
        Kespen staan naast elkaar als het kesp nummer opeenvolgend is (K1, K2, K3, etc.) en ze in hetzelfde rakdeel zitten.
        Kespen zijn "slecht" als `Kesp.is_aangetast` True is of ze een gebrek hebben."""

        consecutive_slecht = 0
        last_number = None

        for kesp in self.onderbouw.kespen:
            if not last_number is None:
                if kesp.kesp_nummer_main == last_number + 1 and kesp.is_slecht:
                    consecutive_slecht += 1
                else:
                    consecutive_slecht = 0

            if consecutive_slecht >= 5:
                return True

            last_number = kesp.kesp_nummer_main

        return False

    @computed_field
    @property
    def lengte_m(self) -> float | None | OnverwachtResultaat:
        """Lengte van het rakdeel in meters.

        Als lengte_m_omschrijving beschikbaar is, wordt deze gebruikt, anders wordt de lengte afgeleid a.d.h.v. de paalafstanden in de onderbouw.
        """

        return self.lengte_m_omschrijving or self.lengte_m_afgeleid

    @property
    def lengte_m_afgeleid(self) -> float | None | OnverwachtResultaat:
        """Lengte van het rakdeel in meters afgeleid a.d.h.v. de paalafstanden in de onderbouw.

        Returns
        -------
        float | None | OnverwachtResultaat
        - float: de opgetelde hoh_afstanden van de palen in de eerste rij van de onderbouw, omgerekend naar meters
        - None: als er geen palen in de onderbouw zijn
        - OnverwachtResultaat: als de paal data fouten bevat, bijvoorbeeld:
            - Ontbrekende hoh_afstand_cm voor een paal
            - Cyclische paalreferenties via hoh_paalnummer
            - Ontbrekende paalreferenties (bijvoorbeeld een ontbrekende P1.13 in een reeks van P1.1 t/m P1.20)
        """

        # Get consecutive palen in the first row
        consecutive_palen = self.onderbouw.get_consecutive_palen()

        if consecutive_palen == []:
            return None
        if not consecutive_palen:
            return consecutive_palen

        # Calculate total distance between palen
        total_length_cm = sum(paal.hoh_afstand_cm for paal in consecutive_palen)

        # Convert to meters
        total_length_m = total_length_cm / 100.0

        return total_length_m

    @computed_field
    @property
    def aantal_scheuren_per_meter(self) -> float | None:
        """Scheur-dichtheid per meter."""
        if not self.lengte_m:
            return None

        aantal_scheuren = self.bovenbouw.totaal_aantal_scheuren
        return round(aantal_scheuren / self.lengte_m, 2)

    def model_post_init(self, __context) -> None:
        """Classificeer toestandsbepaling direct na initialisatie."""
        if self.toestand_onderdelen:
            self.assign_toestandsbepalingen_to_children()

    @staticmethod
    def get_for_constructie_naam(rakdeel_id: str, obj_dict: dict[str, list[T]]) -> list[T]:
        """Haalt een lijst van objecten (Paal of Kesp) op voor dit rakdeel op basis van de constructie naam."""

        rakdeel_id_lower = rakdeel_id.lower()
        key = next((key for key in obj_dict.keys() if key.lower().startswith(rakdeel_id_lower)), None)

        return obj_dict.get(key, [])

    def assign_toestandsbepalingen_to_children(self):
        """Classificeer toestandstabel en verdeel onder de onderdelen van het rakdeel
        (vloer, onderbouw, bovenbouw, onderloopsheidscherm). Toestandbepalingen die niet
        geclassificeerd kunnen worden worden aan het rakdeel zelf toegevoegd."""

        rakdeel_toestand_onderdelen = []

        # TODO @Sammie wat doen we hier als een toestandonderdeel wel matcht op bijv. vloer,
        # maar er geen vloer object is binnen dit rakdeel? Vloer aanmaken of negeren? - Matthias

        # Assign toestandsbepalingen to children based on CONSTRUCTIEONDERDEEL_MAPPING
        for toestand_onderdeel in self.toestand_onderdelen:
            if toestand_onderdeel.is_vloer():
                if not self.onderbouw.vloer:
                    self.onderbouw.vloer = Vloer(materiaal=NietBeschikbaar.LEEG)
                    self.onderbouw.vloer.toestand_onderdelen.append(toestand_onderdeel)
                else:
                    self.onderbouw.vloer.toestand_onderdelen.append(toestand_onderdeel)
            elif self.onderbouw and toestand_onderdeel.is_onderbouw():
                self.onderbouw.toestand_onderdelen.append(toestand_onderdeel)

            elif self.bovenbouw and toestand_onderdeel.is_bovenbouw():
                self.bovenbouw.toestand_onderdelen.append(toestand_onderdeel)

            elif self.onderbouw.onderloopsheidscherm and toestand_onderdeel.is_onderloopsheidscherm():
                self.onderbouw.onderloopsheidscherm.toestand_onderdelen.append(toestand_onderdeel)

            else:
                rakdeel_toestand_onderdelen.append(toestand_onderdeel)

        # Assign toestandsbepalingen that could not be classified to the rakdeel itself
        self.toestand_onderdelen = rakdeel_toestand_onderdelen

    def assign_overige_gebreken_to_children(self, omschrijvingen: list[GebrekOmschrijving]) -> None:
        """Assign linked defects without moving or copying their source descriptions.

        Parameters
        ----------
        omschrijvingen : list[GebrekOmschrijving]
            Source descriptions on this rakdeel with completed extraction results.

        Raises
        ------
        ValueError
            If a description is unclassified or a defect type has no destination.
        """
        assignments: list[tuple[RakBaseModel, GekoppeldGebrek]] = []
        for omschrijving in omschrijvingen:
            if omschrijving.extracted_gebreken is None:
                raise ValueError(f"Gebrekomschrijving {omschrijving.codering!r} has not been classified yet.")

            for gebrek in omschrijving.extracted_gebreken:
                target = self._gebrek_target(gebrek, omschrijving.codering)
                assignments.append((target, GekoppeldGebrek(omschrijving=omschrijving, gebrek=gebrek)))

        source_ids = {id(omschrijving) for omschrijving in omschrijvingen}
        for node in self._walk_hierarchy():
            node.gekoppelde_gebreken[:] = [
                gekoppeld for gekoppeld in node.gekoppelde_gebreken if id(gekoppeld.omschrijving) not in source_ids
            ]
        for target, gekoppeld in assignments:
            target.gekoppelde_gebreken.append(gekoppeld)

    def _gebrek_target(self, gebrek: GebrekVariant, codering: str) -> RakBaseModel:
        """Find the destination for one classified defect.

        Parameters
        ----------
        gebrek : GebrekVariant
            Classified defect to assign.
        codering : str
            Source coding used to find a pile or crossbeam.

        Returns
        -------
        RakBaseModel
            Destination component.

        Raises
        ------
        ValueError
            If no destination is configured for the defect type.
        """
        if isinstance(gebrek, ScheurHout):
            kesp_id = get_kesp_id(codering)
            if kesp_id:
                kesp = next((item for item in self.onderbouw.kespen if item.kesp_nummer == kesp_id), None)
                if kesp is not None:
                    return kesp
                logger.warning(f"Gevonden kesp ID '{kesp_id}' in gebrekcodering zonder overeenkomende kesp in rakdeel.")
            paal_id = get_paal_id(codering)
            if paal_id:
                paal = next((item for item in self.onderbouw.palen if item.paal_nummer == paal_id), None)
                if paal is not None:
                    return paal
                logger.warning(f"Gevonden paal ID '{paal_id}' in gebrekcodering zonder overeenkomende paal in rakdeel.")
            return self.onderbouw

        if isinstance(gebrek, (Scheur, LokaalVerdwenenMetselwerk, GrondVoerendGat, BuikInWand, Scheefstand)):
            return self.bovenbouw

        if isinstance(gebrek, OnderloopsheidschermBeschadigd):
            if self.onderbouw.onderloopsheidscherm is None:
                logger.warning("Onderloopsheidscherm ontbreekt, wordt aangemaakt vanwege vondst gebrek")
                self.onderbouw.onderloopsheidscherm = Onderloopsheidscherm()

            return self.onderbouw.onderloopsheidscherm

        if isinstance(gebrek, VloerBeschadigd):
            return self.onderbouw.vloer

        if isinstance(gebrek, OnbekendGebrek):
            return self

        raise ValueError(f"No destination configured for defect type {type(gebrek).__name__}")
