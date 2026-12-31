"""Classification helpers for the flat models."""

from functools import reduce
from operator import or_
from typing import get_args

from openai import AzureOpenAI
from pydantic import BaseModel, ConfigDict, TypeAdapter, create_model

from tekstherkenning_ark.llm_classifier import (
    GEBREK_PROMPT,
    RAKDEEL_PROMPT,
    _collection_of,
    extract_model_from_text,
)
from tekstherkenning_ark.models_new.base import SourceModel
from tekstherkenning_ark.models_new.gebrek import Gebrek, GebrekVariant
from tekstherkenning_ark.models_new.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models_new.rakdeel import Rakdeel
from tekstherkenning_ark.models_new.rakdeel_info import RakdeelInfo


class _GebrekCollection(BaseModel):
    """Typed base for the generated defect classification response."""

    items: list[BaseModel]


def _response_model(model: type[BaseModel], excluded: set[str]) -> type[BaseModel]:
    """Build a strict response model without source-owned fields.

    Parameters
    ----------
    model : type[BaseModel]
        Domain model containing the classification fields.
    excluded : set[str]
        Fields assigned from the source rather than extracted by the LLM.

    Returns
    -------
    type[BaseModel]
        Model suitable for an LLM structured response.
    """
    fields = {name: (field.annotation, field) for name, field in model.model_fields.items() if name not in excluded}
    return create_model(model.__name__, __config__=ConfigDict(extra="forbid"), **fields)


def build_gebrek_collection() -> type[_GebrekCollection]:
    """Build the response collection and verify coverage of stored defect types.

    Returns
    -------
    type[_GebrekCollection]
        Structured response containing every supported defect type.

    Raises
    ------
    ValueError
        If the classification subclasses and storage union differ.
    """
    variants = get_args(get_args(GebrekVariant)[0])
    collection = _collection_of(Gebrek)
    extracted = get_args(collection.model_fields["items"].annotation)[0]
    extracted_types = set(get_args(extracted) or (extracted,))
    if extracted_types != set(variants):
        missing = sorted(model.__name__ for model in extracted_types - set(variants))
        unexpected = sorted(model.__name__ for model in set(variants) - extracted_types)
        raise ValueError(f"Gebrek subtype mismatch: missing={missing}, unexpected={unexpected}")

    excluded = set(SourceModel.model_fields) | {"model_pad", "codering", "gebreksomschrijving"}
    response_types = tuple(_response_model(model, excluded) for model in variants)
    response_union = reduce(or_, response_types)
    return create_model("GebrekClassificatie", __base__=_GebrekCollection, items=(list[response_union], ...))


def classify_gebreksomschrijving(
    description: GebrekOmschrijving,
    response_model: type[_GebrekCollection],
    client: AzureOpenAI | None,
    use_cache: bool,
) -> list[GebrekVariant]:
    """Classify a source description and attach it to every resulting defect.

    Parameters
    ----------
    description : GebrekOmschrijving
        Source description to classify.
    response_model : type[_GebrekCollection]
        Structured response model for defect classification.
    client : AzureOpenAI | None
        Optional shared Azure client.
    use_cache : bool
        Whether to reuse cached results.

    Returns
    -------
    list[GebrekVariant]
        Classified defects referring to the original source object.
    """
    response = extract_model_from_text(
        response_model,
        GEBREK_PROMPT,
        f"Codering: {description.codering}\nOmschrijving: {description.omschrijving}",
        client=client,
        use_cache=use_cache,
    )
    adapter = TypeAdapter(GebrekVariant)
    return [
        adapter.validate_python(
            {
                **item.model_dump(),
                "rak_id": description.rak_id,
                "rakdeel_name": description.rakdeel_name,
                "model_pad": description.model_pad,
                "codering": description.codering,
                "gebreksomschrijving": description,
            }
        )
        for item in response.items
    ]


def classify_rakdeel(
    rakdeel: Rakdeel, response_model: type[BaseModel], client: AzureOpenAI | None, use_cache: bool
) -> RakdeelInfo:
    """Classify a rakdeel description and attach its source.

    Parameters
    ----------
    rakdeel : Rakdeel
        Rakdeel whose construction description is classified.
    response_model : type[BaseModel]
        Structured response model for construction classification.
    client : AzureOpenAI | None
        Optional shared Azure client.
    use_cache : bool
        Whether to reuse cached results.

    Returns
    -------
    RakdeelInfo
        Extracted information with the original source rakdeel.

    Raises
    ------
    ValueError
        If the source rakdeel identifier or description is invalid.
    """
    if not isinstance(rakdeel.rakdeel_name, str) or not isinstance(rakdeel.omschrijving, str):
        raise ValueError("Cannot classify a rakdeel with an invalid rakdeel_name or omschrijving")
    response = extract_model_from_text(
        response_model, RAKDEEL_PROMPT, rakdeel.omschrijving, client=client, use_cache=use_cache
    )
    return RakdeelInfo.model_validate(
        {**response.model_dump(), "rak_id": rakdeel.rak_id, "rakdeel_name": rakdeel.rakdeel_name, "rakdeel": rakdeel}
    )
