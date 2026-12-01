"""Tests for the typed defect models and their Azure Structured Outputs schema."""

from typing import get_args

import pytest
from openai.lib._parsing import type_to_response_format_param
from pydantic import BaseModel, ValidationError

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models.gebrek import (
    GEBREK_MODEL_TYPES,
    Gebrek,
    GebrekCollection,
    GebrekCollectionItem,
    OnbekendGebrek,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
)
from tekstherkenning_ark.models.rak import Rak

CLASSIFIED_DEFECT_TYPES = tuple(model for model in GEBREK_MODEL_TYPES if model is not Gebrek)


def _walk_schema(value):
    """Yield every object node from a JSON Schema tree."""
    if isinstance(value, dict):
        yield value
        yield from (node for definition in value.get("$defs", {}).values() for node in _walk_schema(definition))
        yield from (node for child in value.get("properties", {}).values() for node in _walk_schema(child))
        if isinstance(value.get("items"), dict):
            yield from _walk_schema(value["items"])
        yield from (node for child in value.get("anyOf", []) for node in _walk_schema(child))


def _max_object_depth(schema, definitions, depth=0, seen_refs=frozenset()):
    """Return maximum nested object depth while resolving local definitions."""
    if "$ref" in schema:
        reference = schema["$ref"]
        name = reference.rsplit("/", 1)[-1]
        if name in seen_refs:
            return depth
        return _max_object_depth(definitions[name], definitions, depth, seen_refs | {name})
    if schema.get("type") == "object":
        depth += 1
    children = []
    for key in ("properties", "items"):
        child = schema.get(key)
        if isinstance(child, dict):
            children.extend(child.values() if key == "properties" else [child])
    children.extend(schema.get("anyOf", []))
    return max(
        (_max_object_depth(child, definitions, depth, seen_refs) for child in children),
        default=depth,
    )


@pytest.mark.parametrize("defect_type", CLASSIFIED_DEFECT_TYPES)
def test_classified_models_are_standalone_tagged_models(defect_type: type[BaseModel]) -> None:
    """Each classified type owns its fields and has a literal tag."""
    assert defect_type.__bases__ == (BaseModel,)
    assert defect_type.model_fields["type"].default
    assert all(field.description for field in defect_type.model_fields.values())
    assert all(
        defect_type.model_fields[field].exclude is None for field in ("codering", "omschrijving", "figuurnummer")
    )


def test_collection_round_trip_keeps_distinct_types_and_source_values() -> None:
    """Round-trip multiple distinct types and preserve application-supplied provenance."""
    collection = GebrekCollection(
        gebreken=[
            Scheur(
                codering="GB-1",
                omschrijving="Scheur",
                figuurnummer="F1",
                afstand_van_startrak_m=2.5,
                scheurwijdte_mm=NietBeschikbaar.NIET_MEETBAAR,
            ),
            ScheurMetselwerk(
                codering="GB-2",
                omschrijving="Scheur in metselwerk",
                figuurnummer="F2",
                orientatie="verticaal",
            ),
            ScheurHout(
                codering="GB-3",
                omschrijving="Scheur in paal",
                figuurnummer="F3",
                diepte_cm=8.0,
            ),
            OnbekendGebrek(
                codering="GB-4",
                omschrijving="Niet te classificeren",
                figuurnummer="F4",
                reden="Geen ondersteund gebrekstype past bij de omschrijving.",
            ),
        ]
    )

    restored = GebrekCollection.model_validate_json(collection.model_dump_json())

    assert [type(defect) for defect in restored.gebreken] == [
        Scheur,
        ScheurMetselwerk,
        ScheurHout,
        OnbekendGebrek,
    ]
    assert [(defect.codering, defect.omschrijving, defect.figuurnummer) for defect in restored.gebreken] == [
        ("GB-1", "Scheur", "F1"),
        ("GB-2", "Scheur in metselwerk", "F2"),
        ("GB-3", "Scheur in paal", "F3"),
        ("GB-4", "Niet te classificeren", "F4"),
    ]
    assert restored.gebreken[0].scheurwijdte_mm is NietBeschikbaar.NIET_MEETBAAR


def test_rak_round_trip_keeps_each_concrete_defect_type() -> None:
    """Keep concrete defect classes when the flat list is persisted in the hierarchy."""
    collection = GebrekCollection(
        gebreken=[
            Scheur(codering="GB-1", omschrijving="Scheur", figuurnummer="F1"),
            ScheurMetselwerk(codering="GB-2", omschrijving="Scheur in metselwerk", figuurnummer="F2"),
            ScheurHout(codering="GB-3", omschrijving="Scheur in paal", figuurnummer="F3"),
            OnbekendGebrek(codering="GB-4", omschrijving="Onbekend", figuurnummer="F4", reden="Geen match."),
        ]
    )
    rak = Rak(
        raknaam="TESTRAK",
        totale_lengte_m=10.0,
        rakdelen=[],
        gebreken=collection.gebreken,
    )

    restored = Rak.model_validate_json(rak.model_dump_json())

    assert [type(defect) for _, defect in restored.alle_gebreken] == [
        Scheur,
        ScheurMetselwerk,
        ScheurHout,
        OnbekendGebrek,
    ]


def test_computed_measurements_remain_available_without_defect_inheritance() -> None:
    """Keep computed extent behavior on standalone measurement types."""
    from tekstherkenning_ark.models.gebrek import BuikInWand, Scheefstand

    buik = BuikInWand(start_buik_van_startrak_m_ingevuld=2.0, lengte_buik_m_ingevuld=3.0)
    scheefstand = Scheefstand(eind_scheefstand_van_startrak_m_ingevuld=8.0, lengte_scheefstand_m_ingevuld=2.0)

    assert buik.eind_buik_van_startrak_m == 5.0
    assert scheefstand.start_scheefstand_van_startrak_m == 6.0


def test_type_tags_reject_other_defect_labels() -> None:
    """Prevent union parsing from confusing standalone models with overlapping fields."""
    with pytest.raises(ValidationError):
        Scheur.model_validate({"type": "scheur_hout"})


def test_extractable_values_document_all_missing_value_meanings() -> None:
    """Keep the supported empty, not-applicable and not-measurable meanings explicit."""
    for model in CLASSIFIED_DEFECT_TYPES:
        for field_name, field in model.model_fields.items():
            if field_name in {"type", "codering", "omschrijving", "figuurnummer", "reden", "is_beschadigd"}:
                continue
            assert "'NVT'" in field.description
            assert "'NM'" in field.description
            assert "''" in field.description


def test_actual_openai_schema_is_supported_by_azure_structured_outputs() -> None:
    """Validate the strict schema produced by the installed OpenAI Pydantic helper."""
    response_format = type_to_response_format_param(GebrekCollection)
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    schema = response_format["json_schema"]["schema"]
    definitions = schema["$defs"]
    object_schemas = [node for node in _walk_schema(schema) if node.get("type") == "object"]

    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["gebreken"]
    assert schema["properties"]["gebreken"]["items"]["anyOf"]
    assert "oneOf" not in {key for node in _walk_schema(schema) for key in node}
    assert "const" not in {key for node in _walk_schema(schema) for key in node}
    assert "anyOf" in {key for node in _walk_schema(schema) for key in node}
    assert all(node["additionalProperties"] is False for node in object_schemas)
    assert all(set(node.get("required", [])) == set(node.get("properties", {})) for node in object_schemas)

    allowed_keywords = {
        "$defs",
        "$ref",
        "additionalProperties",
        "anyOf",
        "description",
        "enum",
        "items",
        "properties",
        "required",
        "title",
        "type",
    }
    assert all(key in allowed_keywords for node in _walk_schema(schema) for key in node)
    assert sum(len(node.get("properties", {})) for node in object_schemas) <= 100
    assert _max_object_depth(schema, definitions) <= 5

    schema_strings = sum(
        len(value)
        for node in _walk_schema(schema)
        for key, value in node.items()
        if (key in {"properties"} and isinstance(value, dict))
        for value in value
    )
    schema_strings += sum(len(name) for name in definitions)
    schema_strings += sum(
        len(value) for node in _walk_schema(schema) for value in node.get("enum", []) if isinstance(value, str)
    )
    assert schema_strings < 15_000

    for model in CLASSIFIED_DEFECT_TYPES:
        model_schema = definitions[model.__name__]
        properties = model_schema["properties"]
        assert model.model_fields["type"].default in properties["type"]["enum"]
        assert not {"codering", "omschrijving", "figuurnummer"} & set(properties)


def test_response_type_union_is_explicit_and_unambiguous() -> None:
    """Use a plain union so the generated schema stays nested-anyOf, not oneOf."""
    assert set(get_args(GebrekCollectionItem)) == set(CLASSIFIED_DEFECT_TYPES)
