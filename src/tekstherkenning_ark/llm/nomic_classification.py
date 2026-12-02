"""Classify imported Nomic defect descriptions."""

from typing import Annotated, get_args, get_origin

from tekstherkenning_ark.llm.llm_classifier import GEBREK_PROMPT, _collection_of, extract_list_of_models_from_text
from tekstherkenning_ark.models.gebrek import Gebrek
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models.rak_base_model import RakBaseModel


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


def classify_gebreken(root: RakBaseModel) -> None:
    """Classify unprocessed source descriptions serially.

    Parameters
    ----------
    root : RakBaseModel
        Root of the hierarchy to classify.

    """
    _validate_gebrek_subtype_coverage()
    owners = list(root._walk_hierarchy())
    pending_descriptions = [
        description
        for owner in owners
        for description in owner.gebreksomschrijvingen
        if description.extracted_gebreken is None
    ]
    if not pending_descriptions:
        return

    for description in pending_descriptions:
        description.extracted_gebreken = extract_list_of_models_from_text(
            Gebrek,
            GEBREK_PROMPT,
            description.omschrijving,
        )
