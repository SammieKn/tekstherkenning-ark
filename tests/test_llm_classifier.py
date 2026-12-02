"""Tests for structured LLM classification helpers."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import get_args
from unittest.mock import Mock

import pytest
from pydantic import BaseModel

from tekstherkenning_ark.llm import llm_classifier


@pytest.fixture
def gebrek_module(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """Load Gebrek without importing application modules that still use its former classifier base."""
    classifier_module_name = "tekstherkenning_ark.llm.llmclassifier"
    legacy_classifier_module = ModuleType(classifier_module_name)
    legacy_classifier_module.LLMClassifier = BaseModel
    monkeypatch.setitem(sys.modules, classifier_module_name, legacy_classifier_module)

    models_package_name = "tekstherkenning_ark.models"
    models_package = ModuleType(models_package_name)
    models_package.__path__ = [
        str(Path(__file__).resolve().parents[1] / "src" / "tekstherkenning_ark" / "models")
    ]
    monkeypatch.setitem(sys.modules, models_package_name, models_package)

    classification_module_name = "tekstherkenning_ark.llm.gebrek_classificatie"
    monkeypatch.delitem(sys.modules, classification_module_name, raising=False)
    gebrek_module_name = "tekstherkenning_ark.models.gebrek"
    monkeypatch.delitem(sys.modules, gebrek_module_name, raising=False)

    gebrek_path = Path(__file__).resolve().parents[1] / "src" / "tekstherkenning_ark" / "models" / "gebrek.py"
    spec = importlib.util.spec_from_file_location(gebrek_module_name, gebrek_path)
    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, gebrek_module_name, module)
    try:
        spec.loader.exec_module(module)
        yield module
    finally:
        sys.modules.pop(classification_module_name, None)


def _collection_item_types(collection_model: type[BaseModel]) -> set[type[BaseModel]]:
    """Return the model types accepted by a collection's items field."""
    items_type = collection_model.model_fields["items"].annotation
    item_union = get_args(items_type)[0]
    return set(get_args(item_union))


def test_collection_of_contains_all_recursive_gebrek_subclasses(gebrek_module: ModuleType) -> None:
    """The generated collection accepts each direct and nested Gebrek subtype."""
    expected_names = {
        "Scheur",
        "ScheurMetselwerk",
        "ScheurHout",
        "GrondVoerendGat",
        "BuikInWand",
        "Scheefstand",
        "LokaalVerdwenenMetselwerk",
        "OnderloopsheidschermBeschadigd",
    }
    gebrek_subclasses = {getattr(gebrek_module, name) for name in expected_names}

    collection_model = llm_classifier._collection_of(gebrek_module.Gebrek)

    assert _collection_item_types(collection_model) == gebrek_subclasses


def test_extract_list_of_models_returns_items_from_collection(
    gebrek_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """List extraction returns parsed items and forwards classifier arguments."""
    expected_items = [
        gebrek_module.ScheurMetselwerk.model_construct(),
        gebrek_module.GrondVoerendGat.model_construct(),
    ]
    captured: dict[str, object] = {}

    def fake_extract(
        response_format: type[BaseModel],
        system_prompt: str,
        omschrijving: str,
        client: object,
        use_cache: bool,
    ) -> BaseModel:
        captured.update(
            response_format=response_format,
            system_prompt=system_prompt,
            omschrijving=omschrijving,
            client=client,
            use_cache=use_cache,
        )
        return response_format(items=expected_items)

    extract_mock = Mock(side_effect=fake_extract)
    monkeypatch.setattr(llm_classifier, "extract_model_from_text", extract_mock)
    client = object()

    result = llm_classifier.extract_list_of_models_from_text(
        gebrek_module.Gebrek,
        "system prompt",
        "user prompt",
        client=client,
        use_cache=False,
    )

    assert result == expected_items
    assert [type(item) for item in result] == [type(item) for item in expected_items]
    assert _collection_item_types(captured["response_format"]) == {
        getattr(gebrek_module, name)
        for name in {
            "Scheur",
            "ScheurMetselwerk",
            "ScheurHout",
            "GrondVoerendGat",
            "BuikInWand",
            "Scheefstand",
            "LokaalVerdwenenMetselwerk",
            "OnderloopsheidschermBeschadigd",
        }
    }
    assert captured["system_prompt"] == "system prompt"
    assert captured["omschrijving"] == "user prompt"
    assert captured["client"] is client
    assert captured["use_cache"] is False
    extract_mock.assert_called_once()
