"""Tests for structured LLM classification helpers."""

from __future__ import annotations

from typing import get_args
from unittest.mock import Mock

import pytest
from pydantic import BaseModel

from tekstherkenning_ark.llm import llm_classifier
from tekstherkenning_ark.models.gebrek import (
    BuikInWand,
    Gebrek,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    OnderloopsheidschermBeschadigd,
    Scheefstand,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
)

GEBREK_SUBCLASSES = {
    Scheur,
    ScheurMetselwerk,
    ScheurHout,
    GrondVoerendGat,
    BuikInWand,
    Scheefstand,
    LokaalVerdwenenMetselwerk,
    OnderloopsheidschermBeschadigd,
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
        captured.append(
            (response_format, system_prompt, omschrijving, client, use_cache)
        )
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
