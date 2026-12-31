"""Tests for the flat Pydantic model layer."""

from types import UnionType
from typing import Annotated, Union, get_args, get_origin

import pytest
from pydantic import BaseModel
from pydantic.functional_validators import WrapValidator

from tekstherkenning_ark import models_new
from tekstherkenning_ark.enums import NietBeschikbaar, OnverwachtResultaatType
from tekstherkenning_ark.models import gebrek as old_gebrek
from tekstherkenning_ark.models.boorweerstandsmeting import Boorweerstandsmeting as OldBoorweerstandsmeting
from tekstherkenning_ark.models.bovenbouw import Bovenbouw as OldBovenbouw
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving as OldGebrekOmschrijving
from tekstherkenning_ark.models.houtmonster import Houtmonster as OldHoutmonster
from tekstherkenning_ark.models.kesp import Kesp as OldKesp
from tekstherkenning_ark.models.onderbouw import Onderbouw as OldOnderbouw
from tekstherkenning_ark.models.onderloopsheidscherm import Onderloopsheidscherm as OldOnderloopsheidscherm
from tekstherkenning_ark.models.onverwacht_resultaat import OnverwachtResultaat as OldOnverwachtResultaat
from tekstherkenning_ark.models.paal import Paal as OldPaal
from tekstherkenning_ark.models.rak import Rak as OldRak
from tekstherkenning_ark.models.rakdeel import Rakdeel as OldRakdeel
from tekstherkenning_ark.models.rakdeel_info import RakdeelInfo as OldRakdeelInfo
from tekstherkenning_ark.models.toestand_onderdeel import ToestandOnderdeel as OldToestandOnderdeel
from tekstherkenning_ark.models.vloer import Vloer as OldVloer

RELATION_FIELDS = {
    "gebreksomschrijvingen",
    "toestand_onderdelen",
    "extracted_gebreken",
    "extracted_info",
    "rakdelen",
    "bovenbouw",
    "onderbouw",
    "vloer",
    "onderloopsheidscherm",
    "palen",
    "kespen",
    "houtmonsters",
    "unassigned_palen",
    "unassigned_kespen",
    "unassigned_houtmonsters",
    "boorweerstandsmetingen",
    "nomic_document",
    "nomic_samenvattingen",
    "nomic_wijzigingen",
}


@pytest.mark.parametrize(
    ("old", "new", "excluded"),
    [
        (OldRak, models_new.Rak, RELATION_FIELDS),
        (OldRakdeel, models_new.Rakdeel, RELATION_FIELDS),
        (OldBoorweerstandsmeting, models_new.Boorweerstandsmeting, RELATION_FIELDS),
        (OldBovenbouw, models_new.Bovenbouw, RELATION_FIELDS),
        (OldOnderbouw, models_new.Onderbouw, RELATION_FIELDS),
        (OldOnderloopsheidscherm, models_new.Onderloopsheidscherm, RELATION_FIELDS),
        (OldVloer, models_new.Vloer, RELATION_FIELDS),
        (OldHoutmonster, models_new.Houtmonster, RELATION_FIELDS),
        (OldKesp, models_new.Kesp, RELATION_FIELDS),
        (OldPaal, models_new.Paal, RELATION_FIELDS),
        (OldGebrekOmschrijving, models_new.GebrekOmschrijving, RELATION_FIELDS),
        (OldRakdeelInfo, models_new.RakdeelInfo, set()),
        (OldToestandOnderdeel, models_new.ToestandOnderdeel, set()),
        (OldOnverwachtResultaat, models_new.OnverwachtResultaat, set()),
        *[
            (getattr(old_gebrek, name), getattr(models_new, name), set())
            for name in (
                "Scheur",
                "ScheurMetselwerk",
                "ScheurHout",
                "GrondVoerendGat",
                "BuikInWand",
                "Scheefstand",
                "LokaalVerdwenenMetselwerk",
                "OnderloopsheidschermBeschadigd",
                "VloerBeschadigd",
                "OnbekendGebrek",
            )
        ],
    ],
)
def test_original_scalar_fields_are_preserved(old: type[BaseModel], new: type[BaseModel], excluded: set[str]) -> None:
    """Keep the original fields, defaults, constraints, and descriptions."""
    for name in old.model_fields.keys() - excluded:
        if name in {
            "pagina",
            "aantal_rakdelen",
            "start_object_id",
            "eind_object_id",
            "figuurnummer",
            "positionering_aansluiting_cm",
            "aansluiting_status",
        }:
            continue
        original = old.model_fields[name]
        copied = new.model_fields["rakdeel_name" if name == "rakdeel_id" else name]
        assert copied.is_required() == original.is_required()
        assert copied.default == original.default
        assert copied.metadata == [item for item in original.metadata if not isinstance(item, WrapValidator)]
        assert copied.description == original.description
        old_types = (
            get_args(original.annotation)
            if get_origin(original.annotation) in (Union, UnionType)
            else (original.annotation,)
        )
        new_types = (
            get_args(copied.annotation)
            if get_origin(copied.annotation) in (Union, UnionType)
            else (copied.annotation,)
        )
        old_type_set = {
            models_new.OnverwachtResultaat if item is OldOnverwachtResultaat else item for item in old_types
        }
        if (new is models_new.Paal and name == "aansluiting_status") or (
            new is models_new.Houtmonster
            and name
            in {
                "diameter_paal_ter_hoogte_houtmonster_mm",
                "hoogte_onder_nap_cm",
                "hoogte_tov_onderzijde_fundering_cm",
                "is_wankant_aanwezig",
                "is_aangetast",
                "stichtingjaar",
            }
        ):
            old_type_set.add(NietBeschikbaar)
        assert old_type_set == set(new_types)


def test_rak_contains_flat_records_and_preserves_source_data() -> None:
    """Keep records in separate collections and retain source identifiers."""
    rak = models_new.Rak(
        raknaam="BOW0501",
        totale_lengte_m=205.5,
        rakdelen=[models_new.Rakdeel(rak_id="BOW0501", rakdeel_name="Constructie A", omschrijving="Constructie")],
        gebreksomschrijvingen=[
            models_new.GebrekOmschrijving(
                rak_id="BOW0501",
                rakdeel_name="Constructie A",
                model_pad="onderbouw/palen",
                codering="BOW0501/P1.22/GB",
                omschrijving="Scheur",
                figuurnummer=NietBeschikbaar.LEEG,
                bron="rapport",
            )
        ],
        gebreken=[
            models_new.ScheurHout(
                rak_id="BOW0501", rakdeel_name="Constructie A", codering="BOW0501/P1.22/GB", diepte_cm=3
            )
        ],
    )

    data = rak.model_dump()
    assert data["rakdelen"][0]["rak_id"] == "BOW0501"
    assert "onderbouw" not in data["rakdelen"][0]
    assert data["gebreksomschrijvingen"][0]["bron"] == "rapport"
    assert "extracted_gebreken" not in data["gebreksomschrijvingen"][0]
    assert data["gebreken"][0]["diepte_cm"] == 3
    assert data["gebreken"][0]["codering"] == "BOW0501/P1.22/GB"

    restored = models_new.Rak.model_validate_json(rak.model_dump_json())
    assert isinstance(restored.gebreken[0], models_new.ScheurHout)
    assert restored.gebreken[0].diepte_cm == 3


def test_rak_collections_are_independent() -> None:
    """Adding a record to one rak does not change another rak."""
    first = models_new.Rak(raknaam="A", totale_lengte_m=1)
    second = models_new.Rak(raknaam="B", totale_lengte_m=2)
    first.rakdelen.append(models_new.Rakdeel(rak_id="A", rakdeel_name="A"))
    assert second.rakdelen == []


def test_every_rak_record_has_a_rakdeel_identifier_field() -> None:
    """All record collections expose the rakdeel identifier as a model field."""
    for field in models_new.Rak.model_fields.values():
        if get_origin(field.annotation) is not list:
            continue
        record_type = get_args(field.annotation)[0]
        if get_origin(record_type) is Annotated:
            record_type = get_args(record_type)[0]
        variants = get_args(record_type) if get_origin(record_type) in (Union, UnionType) else (record_type,)
        for variant in variants:
            assert "rakdeel_name" in variant.model_fields, variant.__name__


def test_rak_does_not_store_auxiliary_nomic_records() -> None:
    """Keep Nomic-only records out of the domain model."""
    assert not {"nomic_document", "nomic_samenvattingen", "nomic_wijzigingen"} & models_new.Rak.model_fields.keys()


@pytest.mark.parametrize(
    "gebrek",
    [
        models_new.Scheur(rak_id="A"),
        models_new.ScheurMetselwerk(rak_id="A", orientatie="diagonaal"),
        models_new.ScheurHout(rak_id="A", diepte_cm=3),
        models_new.GrondVoerendGat(rak_id="A", breedte_cm=4),
        models_new.BuikInWand(rak_id="A", uitbuiking_cm=5),
        models_new.Scheefstand(rak_id="A", hoek_graden=6),
        models_new.LokaalVerdwenenMetselwerk(rak_id="A", hoogte_cm=7),
        models_new.OnderloopsheidschermBeschadigd(rak_id="A"),
        models_new.VloerBeschadigd(rak_id="A"),
        models_new.OnbekendGebrek(rak_id="A", voorstel_gebrek="ander", reden_onbekend="onbekend"),
    ],
)
def test_gebrek_subtypes_round_trip(gebrek: models_new.Gebrek) -> None:
    """Keep each defect subtype and its attributes through serialization."""
    rak = models_new.Rak.model_validate({"raknaam": "A", "totale_lengte_m": 1, "gebreken": [gebrek.model_dump()]})
    restored = models_new.Rak.model_validate_json(rak.model_dump_json())
    assert type(restored.gebreken[0]) is type(gebrek)
    assert restored.gebreken[0].model_dump(mode="json") == gebrek.model_dump(mode="json")


def test_unexpected_result_is_preserved_in_component_field() -> None:
    """An existing structured unexpected result remains valid in a field."""
    condition = models_new.ToestandOnderdeel(
        rak_id="A",
        constructie_onderdeel="vloer",
        aangetast=models_new.OnverwachtResultaat(
            rak_id="A",
            waarde="onbekend",
            onverwacht_resultaat_type=OnverwachtResultaatType.INCORRECT_TYPE,
        ),
    )
    restored = models_new.ToestandOnderdeel.model_validate_json(condition.model_dump_json())
    assert isinstance(restored.aangetast, models_new.OnverwachtResultaat)
    assert restored.aangetast.waarde == "onbekend"

    rakdeel = models_new.Rakdeel(
        rak_id="A", rakdeel_name="A", bouwjaar=models_new.OnverwachtResultaat(rak_id="A", waarde="onbekend")
    )
    restored_rakdeel = models_new.Rakdeel.model_validate_json(rakdeel.model_dump_json())
    assert isinstance(restored_rakdeel.bouwjaar, models_new.OnverwachtResultaat)
