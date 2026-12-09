"""Tests for concurrent Nomic defect classification and source-backed results."""

from threading import Barrier

import pytest
from pydantic import BaseModel, ValidationError, create_model

from tekstherkenning_ark import llm_classifier
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models import rak as rak_model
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
    VloerBeschadigd,
)
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving, GebrekVariant
from tekstherkenning_ark.models.gekoppeld_gebrek import GekoppeldGebrek
from tekstherkenning_ark.models.kesp import Kesp
from tekstherkenning_ark.models.onderloopsheidscherm import Onderloopsheidscherm
from tekstherkenning_ark.models.paal import Paal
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

    source = rakdeel.gebreksomschrijvingen[0]
    rakdeel.gekoppelde_gebreken.append(GekoppeldGebrek(omschrijving=source, gebrek=first_gebrek))
    assert rakdeel.gebreken == [first_gebrek]

    rakdeel.gebreksomschrijvingen.append(_description("G3", "Nog niet verwerkt.", None))
    with pytest.raises(ValueError, match="has not been classified"):
        _ = rakdeel.gebreken


def test_classify_gebreken_skips_existing_results_and_classifies_pending_concurrently(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Classify all pending descriptions while preserving existing results, including an empty one."""
    classified_empty = _description("G1", "Geen gebrek.", [])
    classified_result = _description("G2", "Al verwerkt.", [Scheur()])
    pending = _description("TESTRAK/P1.1/GB", "Eerste nieuwe omschrijving.", None)
    pending_second = _description("TESTRAK/K1/GB", "Tweede nieuwe omschrijving.", None)
    pending_third = _description("G5", "Derde nieuwe omschrijving.", None)
    pending_fourth = _description("G6", "Vierde nieuwe omschrijving.", None)
    rak = Rak(
        raknaam="Test",
        totale_lengte_m=10.0,
        rakdelen=[],
        gebreksomschrijvingen=[
            classified_empty,
            classified_result,
            pending,
            pending_second,
            pending_third,
            pending_fourth,
        ],
    )
    calls: list[tuple[type[Gebrek], str, str]] = []
    logs: list[str] = []
    concurrent_calls = Barrier(4)

    def extract(
        response_model: type[Gebrek],
        system_prompt: str,
        user_prompt: str,
    ) -> list[Gebrek]:
        concurrent_calls.wait(timeout=2)
        calls.append((response_model, system_prompt, user_prompt))
        return [Scheur(afstand_van_startrak_m=2.0)]

    monkeypatch.setattr(rak_model, "extract_list_of_models_from_text", extract)
    monkeypatch.setattr(rak_model.logger, "info", logs.append)

    rak.classify_gebreken()

    assert len(calls) == 4
    assert all(call[0] is Gebrek for call in calls)
    assert all(call[1].strip() for call in calls)
    assert {call[2] for call in calls} == {
        f"Codering: {description.codering}\nOmschrijving: {description.omschrijving}"
        for description in (pending, pending_second, pending_third, pending_fourth)
    }
    assert set(logs) == {
        f"Classifying gebreksomschrijving {description.codering}"
        for description in (pending, pending_second, pending_third, pending_fourth)
    }
    assert classified_empty.extracted_gebreken == []
    assert classified_result.extracted_gebreken[0].gebrek_type == "Scheur"
    assert isinstance(pending.extracted_gebreken[0], Scheur)
    assert isinstance(pending_second.extracted_gebreken[0], Scheur)
    assert isinstance(pending_third.extracted_gebreken[0], Scheur)
    assert isinstance(pending_fourth.extracted_gebreken[0], Scheur)


def test_classification_rejects_mismatched_subtype_sets_even_without_pending_descriptions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Detect an incomplete storage union before classification or an early return."""
    collection = create_model("Collection", items=(list[Scheur | GrondVoerendGat], ...))
    monkeypatch.setattr(rak_model, "_collection_of", lambda _base: collection)
    rak = Rak(raknaam="Test", totale_lengte_m=10.0, rakdelen=[])

    with pytest.raises(ValueError, match="Gebrek subtype mismatch"):
        rak.classify_gebreken()


def test_classification_detects_missing_storage_subclass(monkeypatch: pytest.MonkeyPatch) -> None:
    """Report a response subtype that is absent from the source annotation."""

    class NieuweGebrek(BaseModel):
        pass

    collection = create_model("Collection", items=(list[Scheur | NieuweGebrek], ...))
    monkeypatch.setattr(rak_model, "_collection_of", lambda _base: collection)
    rak = Rak(raknaam="Test", totale_lengte_m=10.0, rakdelen=[])

    with pytest.raises(ValueError, match="missing=.*NieuweGebrek"):
        rak.classify_gebreken()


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
    rak.classify_gebreken()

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


@pytest.mark.parametrize(
    ("codering", "target"),
    [("TEST/P1.1/GB", "paal"), ("TEST/K1/GB", "kesp"), ("TEST/P9.9/GB", "onderbouw"), ("GB1", "onderbouw")],
)
def test_classification_links_wood_and_masonry_to_one_source_at_different_destinations(
    monkeypatch: pytest.MonkeyPatch, codering: str, target: str
) -> None:
    """Assign individual defects while sharing the unchanged source description."""
    source = _description(codering, "Scheur in hout en metselwerk.", None)
    source.bron = "inspectie"
    rakdeel = Rakdeel(rakdeel_id="A", gebreksomschrijvingen=[source])
    paal = Paal.model_construct(paal_nummer="P1.1")
    kesp = Kesp.model_construct(kesp_nummer="K1")
    rakdeel.onderbouw.palen.append(paal)
    rakdeel.onderbouw.kespen.append(kesp)
    rak = Rak(raknaam="Test", totale_lengte_m=10, rakdelen=[rakdeel])
    monkeypatch.setattr(
        rak_model, "extract_list_of_models_from_text", lambda *_args: [ScheurHout(), ScheurMetselwerk()]
    )

    rak.classify_gebreken()

    destinations = {"paal": paal, "kesp": kesp, "onderbouw": rakdeel.onderbouw}
    wood = destinations[target].gekoppelde_gebreken[0]
    masonry = rakdeel.bovenbouw.gekoppelde_gebreken[0]
    assert wood.omschrijving is masonry.omschrijving is source
    assert isinstance(wood.gebrek, ScheurHout)
    assert isinstance(masonry.gebrek, ScheurMetselwerk)
    assert wood.gebrek is source.extracted_gebreken[0]
    assert masonry.gebrek is source.extracted_gebreken[1]
    assert rakdeel.gebreksomschrijvingen == [source]
    assert all(not node.gebreksomschrijvingen for node in rakdeel._walk_hierarchy() if node is not rakdeel)
    source.omschrijving = "Aangepaste bron."
    assert wood.omschrijving.omschrijving == masonry.omschrijving.omschrijving == "Aangepaste bron."


def test_classification_routes_known_types_and_keeps_unknown_on_rakdeel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Route known types to components while unknown defects remain on the rakdeel."""
    source = _description("GB1", "Gemengde gebreken.", None)
    rakdeel = Rakdeel(rakdeel_id="A")
    rakdeel.gebreksomschrijvingen.append(source)
    rakdeel.onderbouw.onderloopsheidscherm = Onderloopsheidscherm()
    rak = Rak(raknaam="Test", totale_lengte_m=10, rakdelen=[rakdeel])
    unknown = OnbekendGebrek(voorstel_gebrek="Overig", reden_onbekend="Niet herkend")
    monkeypatch.setattr(
        rak_model,
        "extract_list_of_models_from_text",
        lambda *_args: [
            Scheefstand(),
            ScheurMetselwerk(orientatie="verticaal"),
            VloerBeschadigd(),
            OnderloopsheidschermBeschadigd(),
            unknown,
        ],
    )

    rak.classify_gebreken()

    assert [type(item) for item in rakdeel.bovenbouw.gebreken] == [Scheefstand, ScheurMetselwerk]
    assert [type(item) for item in rakdeel.onderbouw.gebreken] == [VloerBeschadigd]
    assert rakdeel.gebreken == [unknown]
    assert [type(item) for item in rakdeel.onderbouw.onderloopsheidscherm.gebreken] == [OnderloopsheidschermBeschadigd]
    assert len(rakdeel.bovenbouw.scheefstand_met_scheur_in_wand) == 1
    serialized = rak.model_dump_json()
    restored = Rak.model_validate_json(serialized)
    assert restored.rakdelen[0].bovenbouw.scheuren[0].orientatie == "verticaal"
    assert rakdeel.bovenbouw.model_dump()["scheefstand_met_scheur_in_wand"][0][1]["orientatie"] == "verticaal"


def test_missing_screen_routes_to_underbuild(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep screen damage under the onderbouw when no screen exists."""
    source = _description("GB1", "Scherm beschadigd.", None)
    rakdeel = Rakdeel(rakdeel_id="A", gebreksomschrijvingen=[source])
    rak = Rak(raknaam="Test", totale_lengte_m=10, rakdelen=[rakdeel])
    monkeypatch.setattr(
        rak_model, "extract_list_of_models_from_text", lambda *_args: [OnderloopsheidschermBeschadigd()]
    )

    rak.classify_gebreken()

    assert rakdeel.onderbouw.gekoppelde_gebreken[0].omschrijving is source
    assert rakdeel.gebreksomschrijvingen == [source]


def test_same_destination_defects_remain_in_one_description(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep defects together when they all belong to the same component."""
    source = _description("GB1", "Schade aan metselwerk.", None)
    rakdeel = Rakdeel(rakdeel_id="A", gebreksomschrijvingen=[source])
    rak = Rak(raknaam="Test", totale_lengte_m=10, rakdelen=[rakdeel])
    monkeypatch.setattr(
        rak_model,
        "extract_list_of_models_from_text",
        lambda *_args: [Scheur(), GrondVoerendGat(), LokaalVerdwenenMetselwerk(), BuikInWand()],
    )

    rak.classify_gebreken()

    assert all(item.omschrijving is source for item in rakdeel.bovenbouw.gekoppelde_gebreken)
    assert len(rakdeel.bovenbouw.gekoppelde_gebreken) == 4
    assert len(source.extracted_gebreken) == 4
    assert rakdeel.gebreksomschrijvingen == [source]


def test_classification_rejects_repeated_call_but_preserves_linked_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail on a repeated classification without moving or duplicating existing results."""
    source = _description("GB1", "Twee gebreken.", None)
    rakdeel = Rakdeel(rakdeel_id="A", gebreksomschrijvingen=[source])
    rak = Rak(raknaam="Test", totale_lengte_m=10, rakdelen=[rakdeel])
    monkeypatch.setattr(
        rak_model, "extract_list_of_models_from_text", lambda *_args: [ScheurHout(), ScheurMetselwerk()]
    )
    rak.classify_gebreken()

    with pytest.raises(ValueError, match="already.*classified"):
        rak.classify_gebreken()

    assert len(rakdeel.bovenbouw.gebreken) == 1
    assert len(rakdeel.onderbouw.gebreken) == 1


def test_bovenbouw_pairs_cracks_with_bulges_by_source_code() -> None:
    """Pair generated defects using the coding on their descriptions."""
    source = _description("GB1", "Buik met scheur.", [BuikInWand(), ScheurMetselwerk()])
    rakdeel = Rakdeel(rakdeel_id="A")
    rakdeel.gebreksomschrijvingen.append(source)
    rakdeel.assign_overige_gebreken_to_children([source])

    assert len(rakdeel.bovenbouw.buik_met_scheur_in_wand) == 1


def test_classification_skips_existing_results_and_keeps_empty_description_at_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Route existing and newly classified results without reclassifying the former."""
    existing = _description("GB1", "Scheefstand.", [Scheefstand()])
    pending = _description("GB2", "Vloer.", None)
    empty = _description("GB3", "Geen gebrek.", [])
    rakdeel = Rakdeel(rakdeel_id="A", gebreksomschrijvingen=[pending, existing, empty])
    rak = Rak(raknaam="Test", totale_lengte_m=10, rakdelen=[rakdeel])
    calls: list[str] = []

    def classify(_model: type[Gebrek], _prompt: str, text: str) -> list[Gebrek]:
        calls.append(text)
        return [VloerBeschadigd()]

    monkeypatch.setattr(rak_model, "extract_list_of_models_from_text", classify)
    rak.classify_gebreken()

    assert len(calls) == 1
    assert rakdeel.bovenbouw.gekoppelde_gebreken[0].omschrijving is existing
    assert rakdeel.onderbouw.gekoppelde_gebreken[0].omschrijving is pending
    assert rakdeel.gebreksomschrijvingen == [pending, existing, empty]


def test_computed_properties_use_individually_assigned_defects(monkeypatch: pytest.MonkeyPatch) -> None:
    """Preserve crack counts, widths, density and pairings after wrapping and assignment."""
    source = _description("TEST/P1.1/GB", "Hout en wand beschadigd.", None)
    rakdeel = Rakdeel(rakdeel_id="A", lengte_m_omschrijving=20, gebreksomschrijvingen=[source])
    paal = Paal.model_construct(paal_nummer="P1.1")
    rakdeel.onderbouw.palen.append(paal)
    rak = Rak(raknaam="Test", totale_lengte_m=20, rakdelen=[rakdeel])
    defects: list[GebrekVariant] = [
        ScheurHout(scheurwijdte_mm=50),
        ScheurMetselwerk(afstand_van_startrak_m=2, scheurwijdte_mm=1.5),
        ScheurMetselwerk(afstand_van_startrak_m=11, scheurwijdte_mm=3),
        BuikInWand(),
        Scheefstand(),
    ]
    monkeypatch.setattr(rak_model, "extract_list_of_models_from_text", lambda *_args: defects)

    rak.classify_gebreken()

    bovenbouw = rakdeel.bovenbouw
    assert paal.n_scheuren == 1
    assert bovenbouw.totaal_aantal_scheuren == 2
    assert bovenbouw.maximaal_aantal_scheuren_per_10_m == 2
    assert bovenbouw.maximale_scheurwijdte_mm == 3
    assert rakdeel.aantal_scheuren_per_meter == 0.1
    assert bovenbouw.is_buik_in_wand_aanwezig
    assert bovenbouw.is_scheefstand_met_scheur_aanwezig
    assert len(bovenbouw.buik_met_scheur_in_wand) == 2
    assert len(bovenbouw.scheefstand_met_scheur_in_wand) == 2


def test_clearing_and_reclassifying_shared_source_does_not_duplicate_defects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Keep one source and classify it once per run, even when it supplies several destinations."""
    source = _description("GB1", "Hout en metselwerk.", None)
    rakdeel = Rakdeel(rakdeel_id="A", gebreksomschrijvingen=[source])
    rak = Rak(raknaam="Test", totale_lengte_m=10, rakdelen=[rakdeel])
    calls: list[str] = []

    def classify(_model: type[Gebrek], _prompt: str, text: str) -> list[Gebrek]:
        calls.append(text)
        return [ScheurHout(), ScheurMetselwerk()]

    monkeypatch.setattr(rak_model, "extract_list_of_models_from_text", classify)
    rak.classify_gebreken()
    rak.clear_classified_gebreken()

    assert source.extracted_gebreken is None
    assert not rak.alle_gekoppelde_gebreken
    assert rakdeel.gebreksomschrijvingen[0] is source

    rak.classify_gebreken()

    assert len(calls) == 2
    assert len(rak.alle_gekoppelde_gebreken) == 2
    assert all(gekoppeld.omschrijving is source for _, gekoppeld in rak.alle_gekoppelde_gebreken)


def test_linked_source_metadata_is_not_part_of_the_llm_schema() -> None:
    """Do not ask the LLM to generate source descriptions or linked-defect wrappers."""
    schema = llm_classifier._collection_of(Gebrek).model_json_schema()

    assert "GekoppeldGebrek" not in schema["$defs"]
    assert "GebrekOmschrijving" not in schema["$defs"]
    for model in schema["$defs"].values():
        if "properties" in model:
            assert "omschrijving" not in model["properties"]
