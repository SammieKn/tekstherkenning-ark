"""Tests for structured LLM classification helpers."""

from __future__ import annotations

from types import SimpleNamespace
from typing import get_args
from unittest.mock import Mock

import pytest
from pydantic import BaseModel, ValidationError, create_model

from tekstherkenning_ark import llm_classifier
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models.gebrek import (
    BuikInWand,
    Gebrek,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    OnbekendGebrek,
    OnderloopsheidschermBeschadigd,
    Scheefstand,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
)
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving

GEBREK_SUBCLASSES = {
    Scheur,
    ScheurMetselwerk,
    ScheurHout,
    GrondVoerendGat,
    BuikInWand,
    Scheefstand,
    LokaalVerdwenenMetselwerk,
    OnderloopsheidschermBeschadigd,
    OnbekendGebrek,
}


def _collection_item_types(collection_model: type[BaseModel]) -> set[type[BaseModel]]:
    """Return the model types accepted by a collection's items field."""
    items_type = collection_model.model_fields["items"].annotation
    item_union = get_args(items_type)[0]
    return set(get_args(item_union))


def test_collection_of_contains_all_recursive_gebrek_subclasses() -> None:
    """The generated collection accepts each direct and nested Gebrek subtype."""
    collection_model = llm_classifier._collection_of(Gebrek)

    assert _collection_item_types(collection_model) == GEBREK_SUBCLASSES


def test_gebrek_subclass_fields_have_descriptions_and_valid_strict_schema() -> None:
    """Every response-schema field is documented and accepted by OpenAI's strict-schema converter."""
    from openai.lib._pydantic import to_strict_json_schema

    collection_model = llm_classifier._collection_of(Gebrek)
    subclass_types = _collection_item_types(collection_model)

    for model in subclass_types:
        assert all(field.description for field in model.model_fields.values()), model.__name__

    schema = to_strict_json_schema(collection_model)

    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert "items" in schema["required"]
    assert len(schema["properties"]["items"]["items"]["anyOf"]) == len(GEBREK_SUBCLASSES)
    for model in subclass_types:
        assert "kind" in schema["$defs"][model.__name__]["required"]
    assert "reden_onbekend" in schema["$defs"]["OnbekendGebrek"]["required"]


@pytest.mark.parametrize(
    "model",
    [Scheur, ScheurMetselwerk, ScheurHout, GrondVoerendGat, BuikInWand, Scheefstand, LokaalVerdwenenMetselwerk],
)
def test_location_object_ids_survive_extraction_and_source_json(model: type[Gebrek]) -> None:
    """Keep start and end object identifiers for each supported defect type."""
    collection_model = llm_classifier._collection_of(Gebrek)
    collection = collection_model.model_validate(
        {"items": [{"kind": model.__name__, "start_object_id": "P1.12", "eind_object_id": "K2.3"}]}
    )
    source = GebrekOmschrijving(
        codering="G1",
        omschrijving="Gebrek tussen P1.12 en K2.3.",
        figuurnummer="",
        extracted_gebreken=collection.items,
    )
    restored = GebrekOmschrijving.model_validate_json(source.model_dump_json())
    defect = restored.extracted_gebreken[0]

    assert type(defect) is model
    assert defect.start_object_id == "P1.12"
    assert defect.eind_object_id == "K2.3"


@pytest.mark.parametrize(
    "model",
    [Scheur, ScheurMetselwerk, ScheurHout, GrondVoerendGat, BuikInWand, Scheefstand, LokaalVerdwenenMetselwerk],
)
def test_location_object_ids_default_to_empty_for_existing_data(model: type[Gebrek]) -> None:
    """Existing results without location identifiers remain readable."""
    source = GebrekOmschrijving.model_validate(
        {
            "codering": "G1",
            "omschrijving": "Gebrek.",
            "figuurnummer": "",
            "extracted_gebreken": [{"kind": model.__name__}],
        }
    )
    defect = source.extracted_gebreken[0]

    assert defect.start_object_id == NietBeschikbaar.LEEG
    assert defect.eind_object_id == NietBeschikbaar.LEEG


def test_single_location_object_id_leaves_end_empty() -> None:
    """Keep the end location empty when only a start object was extracted."""
    collection_model = llm_classifier._collection_of(Gebrek)
    collection = collection_model.model_validate({"items": [{"kind": "Scheur", "start_object_id": "P1.12"}]})

    assert collection.items[0].start_object_id == "P1.12"
    assert collection.items[0].eind_object_id == NietBeschikbaar.LEEG


def test_location_object_ids_and_defect_descriptions_are_in_response_schema() -> None:
    """Expose location fields and updated defect definitions to the LLM."""
    from openai.lib._pydantic import to_strict_json_schema

    schema = to_strict_json_schema(llm_classifier._collection_of(Gebrek))
    for model in (ScheurMetselwerk, ScheurHout, GrondVoerendGat, BuikInWand, Scheefstand, LokaalVerdwenenMetselwerk):
        properties = schema["$defs"][model.__name__]["properties"]
        assert properties["start_object_id"]["description"]
        assert properties["eind_object_id"]["description"]
        assert "eind_object_id" in schema["$defs"][model.__name__]["required"]

    assert "vloer" in schema["$defs"]["ScheurHout"]["description"]
    assert "betonnen wand" in schema["$defs"]["GrondVoerendGat"]["description"]


def test_extract_cache_and_source_round_trip_preserve_identical_subtypes(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Keep distinct tagged subclasses with identical fields through extraction, cache, and source JSON."""
    monkeypatch.setattr(llm_classifier.constants, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("AZURE_MODEL_NAME", "test-model")
    values = {"afstand_van_startrak_m": 2.0, "breedte_cm": 3, "hoogte_cm": 4, "diepte_cm": 5}
    payload = {
        "items": [
            {"kind": "GrondVoerendGat", **values},
            {"kind": "LokaalVerdwenenMetselwerk", **values},
            {"kind": "ScheurHout", "diepte_cm": 9, "orientatie": "verticaal"},
            {"kind": "OnbekendGebrek", "reden_onbekend": "Geen van de bekende typen past bij de omschrijving."},
        ]
    }

    def parse(**kwargs):
        return SimpleNamespace(output_parsed=kwargs["text_format"].model_validate(payload))

    client = Mock()
    client.responses.parse.side_effect = parse
    expected_types = [GrondVoerendGat, LokaalVerdwenenMetselwerk, ScheurHout, OnbekendGebrek]

    first = llm_classifier.extract_list_of_models_from_text(Gebrek, "system", "omschrijving", client)
    cached = llm_classifier.extract_list_of_models_from_text(Gebrek, "system", "omschrijving", client)
    assert [type(item) for item in first] == expected_types
    assert [type(item) for item in cached] == expected_types
    client.responses.parse.assert_called_once()

    source = GebrekOmschrijving(codering="G1", omschrijving="omschrijving", figuurnummer="", extracted_gebreken=cached)
    restored = GebrekOmschrijving.model_validate_json(source.model_dump_json())
    assert [type(item) for item in restored.extracted_gebreken] == expected_types
    assert restored.extracted_gebreken == cached
    unknown_gebrek = next(item for item in restored.extracted_gebreken if isinstance(item, OnbekendGebrek))
    assert unknown_gebrek.reden_onbekend == "Geen van de bekende typen past bij de omschrijving."


def test_collection_rejects_unknown_kind() -> None:
    """A response with an unknown discriminator must not be classified as another defect."""
    collection_model = llm_classifier._collection_of(Gebrek)
    with pytest.raises(ValidationError):
        collection_model.model_validate({"items": [{"kind": "Unknown"}]})


def test_cache_key_changes_when_response_schema_changes(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A cache written for an earlier schema must not be used by a same-named updated model."""
    monkeypatch.setattr(llm_classifier.constants, "CACHE_DIR", tmp_path)
    monkeypatch.setenv("AZURE_MODEL_NAME", "test-model")
    original_model = create_model("Result", original=(str, ...))
    changed_model = create_model("Result", changed=(str, ...))
    client = Mock()
    client.responses.parse.side_effect = [
        SimpleNamespace(output_parsed=original_model(original="old")),
        SimpleNamespace(output_parsed=changed_model(changed="new")),
    ]

    llm_classifier.extract_model_from_text(original_model, "system", "user", client)
    result = llm_classifier.extract_model_from_text(changed_model, "system", "user", client)

    assert result.changed == "new"
    assert client.responses.parse.call_count == 2


def test_extract_list_of_models_returns_items_from_collection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """List extraction returns parsed items and forwards classifier arguments."""
    expected_items = [
        ScheurMetselwerk.model_construct(),
        GrondVoerendGat.model_construct(),
    ]
    captured: list[tuple[type[BaseModel], str, str, object, bool]] = []

    def fake_extract(
        response_format: type[BaseModel],
        system_prompt: str,
        omschrijving: str,
        client: object,
        use_cache: bool,
    ) -> BaseModel:
        captured.append((response_format, system_prompt, omschrijving, client, use_cache))
        return response_format.model_validate({"items": expected_items})

    extract_mock = Mock(side_effect=fake_extract)
    monkeypatch.setattr(llm_classifier, "extract_model_from_text", extract_mock)
    client = object()

    result = llm_classifier.extract_list_of_models_from_text(
        Gebrek,
        "system prompt",
        "user prompt",
        client=client,
        use_cache=False,
    )

    assert result == expected_items
    assert [type(item) for item in result] == [type(item) for item in expected_items]
    assert len(captured) == 1
    response_format, system_prompt, omschrijving, captured_client, use_cache = captured[0]
    assert _collection_item_types(response_format) == GEBREK_SUBCLASSES
    assert system_prompt == "system prompt"
    assert omschrijving == "user prompt"
    assert captured_client is client
    assert use_cache is False
    extract_mock.assert_called_once()
