"""Tests for parsing unified defect-classification responses."""

from unittest.mock import AsyncMock, patch

import anyio

from tekstherkenning_ark.llm.llmclassifier import LLMClassifier
from tekstherkenning_ark.llm.rakdeel_omschrijving import RakdeelOmschrijving
from tekstherkenning_ark.models.gebrek import (
    BuikInWand,
    Gebrek,
    GebrekCollection,
    GrondVoerendGat,
    OnbekendGebrek,
    Scheur,
)


def test_classification_flattens_collection_and_copies_source_provenance() -> None:
    """Keep distinct same-type items and source metadata from the input row."""

    async def run_test() -> None:
        source = Gebrek(codering="GB9", omschrijving="Brontekst", figuurnummer="12")
        response = GebrekCollection(
            gebreken=[
                Scheur(omschrijving="LLM-tekst", lengte_cm=35),
                Scheur(lengte_cm=10),
                GrondVoerendGat(breedte_cm=20),
                BuikInWand(uitbuiking_cm=4),
                OnbekendGebrek(reden="Niet nader te classificeren"),
            ]
        )

        with patch.object(LLMClassifier, "classificeer_model", new_callable=AsyncMock) as classify_model:
            classify_model.return_value = response
            result = await Gebrek.classify_gebrek(source)

        assert classify_model.await_args.args[0] is GebrekCollection
        assert [type(item) for item in result] == [
            Scheur,
            Scheur,
            GrondVoerendGat,
            BuikInWand,
            OnbekendGebrek,
        ]
        assert result[0].lengte_cm == 35
        assert result[1].lengte_cm == 10
        for item in result:
            assert item.codering == source.codering
            assert item.omschrijving == source.omschrijving
            assert item.figuurnummer == source.figuurnummer

    anyio.run(run_test)


def test_rakdeel_classifier_delegates_through_generic_response_model() -> None:
    """Keep the legacy Rakdeel model compatible with generic classifier dispatch."""

    async def run_test() -> None:
        description = "Kademuur uit 2000"
        expected = RakdeelOmschrijving(bouwjaar=2000, lengte_rakdeel=10.5)

        with patch.object(LLMClassifier, "classificeer_model", new_callable=AsyncMock) as classify_model:
            classify_model.return_value = expected
            result = await RakdeelOmschrijving.classificeer_omschrijving(description)

        assert result is expected
        assert classify_model.await_args.args == (
            RakdeelOmschrijving,
            RakdeelOmschrijving._systeem_prompt,
            description,
            True,
        )

    anyio.run(run_test)


def test_empty_collection_returns_unknown_defect_with_source_provenance() -> None:
    """Represent an empty extraction as an explicit unknown defect."""

    async def run_test() -> None:
        source = Gebrek(codering="GB10", omschrijving="Onbekend", figuurnummer="13")

        with patch.object(LLMClassifier, "classificeer_model", new_callable=AsyncMock) as classify_model:
            classify_model.return_value = GebrekCollection(gebreken=[])
            result = await Gebrek.classify_gebrek(source)

        assert len(result) == 1
        assert isinstance(result[0], OnbekendGebrek)
        assert result[0].codering == source.codering
        assert result[0].omschrijving == source.omschrijving
        assert result[0].figuurnummer == source.figuurnummer
        assert result[0].reden

    anyio.run(run_test)
