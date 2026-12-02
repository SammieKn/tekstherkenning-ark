"""Tests for serial Nomic defect classification and source-backed results."""

import pytest
from pydantic import BaseModel, ValidationError, create_model

from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.llm import llm_classifier, nomic_classification
from tekstherkenning_ark.models.gebrek import Gebrek, GrondVoerendGat, LokaalVerdwenenMetselwerk, Scheur
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving, GebrekVariant
from tekstherkenning_ark.models.rak import Rak
from tekstherkenning_ark.models.rakdeel import Rakdeel


def _description(
    codering: str,
    omschrijving: str,
    extracted_gebreken: list[GebrekVariant] | None,
) -> GebrekOmschrijving:
    """Create a source description with an explicit classification state."""
    return GebrekOmschrijving(
        codering=codering,
        omschrijving=omschrijving,
        figuurnummer=NietBeschikbaar.LEEG,
        extracted_gebreken=extracted_gebreken,
    )


def test_gebreken_property_flattens_results_and_rejects_unclassified_source() -> None:
    """Read extracted defects from all source descriptions and reject pending data."""
    first_gebrek = Scheur(afstand_van_startrak_m=1.5)
    rakdeel = Rakdeel(
        rakdeel_id="A",
        gebreksomschrijvingen=[
            _description("G1", "Eerste bron.", [first_gebrek]),
            _description("G2", "Geen gebrek.", []),
        ],
    )

    assert rakdeel.gebreken == [first_gebrek]

    rakdeel.gebreksomschrijvingen.append(_description("G3", "Nog niet verwerkt.", None))
    with pytest.raises(ValueError, match="has not been classified"):
        _ = rakdeel.gebreken


def test_classify_gebreken_skips_existing_results_and_processes_pending_serially(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Classify pending descriptions in order while preserving any existing result, including an empty one."""
    classified_empty = _description("G1", "Geen gebrek.", [])
    classified_result = _description("G2", "Al verwerkt.", [Scheur()])
    pending = _description("G3", "Eerste nieuwe omschrijving.", None)
    pending_second = _description("G4", "Tweede nieuwe omschrijving.", None)
    rak = Rak(
        raknaam="Test",
        totale_lengte_m=10.0,
        rakdelen=[],
        gebreksomschrijvingen=[classified_empty, classified_result, pending, pending_second],
    )
    calls: list[tuple[type[Gebrek], str, str]] = []

    def extract(
        response_model: type[Gebrek],
        system_prompt: str,
        user_prompt: str,
    ) -> list[Gebrek]:
        calls.append((response_model, system_prompt, user_prompt))
        return [Scheur(afstand_van_startrak_m=2.0)]

    monkeypatch.setattr(nomic_classification, "extract_list_of_models_from_text", extract)

    nomic_classification.classify_gebreken(rak)

    assert len(calls) == 2
    assert all(call[0] is Gebrek for call in calls)
    assert all(call[1].strip() for call in calls)
    assert [call[2] for call in calls] == ["Eerste nieuwe omschrijving.", "Tweede nieuwe omschrijving."]
    assert classified_empty.extracted_gebreken == []
    assert classified_result.extracted_gebreken[0].gebrek_type == "Scheur"
    assert isinstance(pending.extracted_gebreken[0], Scheur)
    assert isinstance(pending_second.extracted_gebreken[0], Scheur)


def test_classification_rejects_mismatched_subtype_sets_even_without_pending_descriptions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Detect an incomplete storage union before classification or an early return."""
    collection = create_model("Collection", items=(list[Scheur | GrondVoerendGat], ...))
    monkeypatch.setattr(nomic_classification, "_collection_of", lambda _base: collection)
    rak = Rak(raknaam="Test", totale_lengte_m=10.0, rakdelen=[])

    with pytest.raises(ValueError, match="Gebrek subtype mismatch"):
        nomic_classification.classify_gebreken(rak)


def test_classification_detects_missing_storage_subclass(monkeypatch: pytest.MonkeyPatch) -> None:
    """Report a response subtype that is absent from the source annotation."""

    class NieuweGebrek(BaseModel):
        pass

    collection = create_model("Collection", items=(list[Scheur | NieuweGebrek], ...))
    monkeypatch.setattr(nomic_classification, "_collection_of", lambda _base: collection)
    rak = Rak(raknaam="Test", totale_lengte_m=10.0, rakdelen=[])

    with pytest.raises(ValueError, match="missing=.*NieuweGebrek"):
        nomic_classification.classify_gebreken(rak)


def test_classification_stores_concrete_results_from_list_extraction(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep distinct extracted models when classifying a source description."""
    source = _description("G1", "Twee gebreken.", None)
    rak = Rak(raknaam="Test", totale_lengte_m=10.0, rakdelen=[], gebreksomschrijvingen=[source])

    def fake_extract(
        response_format: type[BaseModel],
        system_prompt: str,
        omschrijving: str,
        client: object,
        use_cache: bool,
    ) -> BaseModel:
        return response_format.model_validate(
            {
                "items": [
                    {"kind": "GrondVoerendGat", "breedte_cm": 4},
                    {"kind": "LokaalVerdwenenMetselwerk", "breedte_cm": 4},
                ]
            }
        )

    monkeypatch.setattr(llm_classifier, "extract_model_from_text", fake_extract)
    nomic_classification.classify_gebreken(rak)

    assert [type(gebrek) for gebrek in source.extracted_gebreken] == [
        GrondVoerendGat,
        LokaalVerdwenenMetselwerk,
    ]


def test_source_rejects_unknown_or_missing_type() -> None:
    """Do not guess a subtype for a persisted result without a valid discriminator."""
    for item in ({"kind": "Unknown"}, {"lengte_cm": 12}, {"gebrek_type": "Scheur", "lengte_cm": 12}):
        with pytest.raises(ValidationError):
            GebrekOmschrijving.model_validate(
                {"codering": "G1", "omschrijving": "Onbekend", "figuurnummer": "", "extracted_gebreken": [item]}
            )
