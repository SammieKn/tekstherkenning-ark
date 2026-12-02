"""Compatibility bridge for classifying imported Nomic defect descriptions."""

import asyncio

from tekstherkenning_ark.models.gebrek import Gebrek
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models.rak_base_model import RakBaseModel


def _source_to_generic_defect(source: GebrekOmschrijving) -> Gebrek:
    """Preserve source columns when adapting a row to the legacy classifier."""
    values = source.model_dump()
    if "gebrek_type" in values:
        values["nomic_gebrek_type"] = values.pop("gebrek_type")
    return Gebrek(**values)


async def classify_nomic_defects(root: RakBaseModel) -> None:
    """Classify imported descriptions and legacy generic defects.

    Parameters
    ----------
    root : RakBaseModel
        Root of the hierarchy to classify.

    Raises
    ------
    ValueError
        If source descriptions and existing classified defects are both present.
    """
    owners = list(root._walk_hierarchy())
    if any(owner.gebreksomschrijvingen for owner in owners) and any(owner.gebreken for owner in owners):
        raise ValueError("Classified defects already exist; clear them before classifying descriptions again.")
    generic_defects = [(owner, gebrek) for owner in owners for gebrek in owner.gebreken if type(gebrek) is Gebrek]
    source_defects = [
        (owner, _source_to_generic_defect(source)) for owner in owners for source in owner.gebreksomschrijvingen
    ]
    generic_defects.extend(source_defects)
    if not generic_defects:
        return

    classified = await asyncio.gather(*(Gebrek.classify_gebrek(gebrek) for _, gebrek in generic_defects))
    replacements = {id(gebrek): result for (_, gebrek), result in zip(generic_defects, classified)}
    for owner in owners:
        owner.gebreken = [
            replacement for gebrek in owner.gebreken for replacement in replacements.get(id(gebrek), [gebrek])
        ]
    for owner, gebrek in source_defects:
        owner.gebreken.extend(replacements[id(gebrek)])
