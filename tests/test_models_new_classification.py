"""Tests for classification into the flat Rak collections."""

from pathlib import Path
from threading import Barrier, Event, Lock
from types import SimpleNamespace
from typing import TypeVar
from unittest.mock import Mock

import pandas as pd
import pytest
from openai import AzureOpenAI
from openai.lib._pydantic import to_strict_json_schema
from pydantic import BaseModel

from tekstherkenning_ark import constants
from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import Base
from tekstherkenning_ark.enums import (
    MateriaalBovenbouw,
    MateriaalFundering,
    MateriaalOnderbouw,
    MateriaalVloer,
    NietBeschikbaar,
)
from tekstherkenning_ark.models_new import Bovenbouw, Onderbouw, Onderloopsheidscherm, Vloer, classificatie
from tekstherkenning_ark.models_new.gebrek import GrondVoerendGat, ScheurHout, ScheurMetselwerk
from tekstherkenning_ark.models_new.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.models_new.rak import Rak
from tekstherkenning_ark.models_new.rakdeel import Rakdeel
from tekstherkenning_ark.models_new.rakdeel_info import RakdeelInfo

T = TypeVar("T", bound=BaseModel)


def test_structural_generation_populates_classified_components_without_inventing_presence() -> None:
    """Generate per-rakdeel components and apply only evidenced floor and screen presence."""
    first = Rakdeel(rak_id="RAK", rakdeel_name="A")
    second = Rakdeel(rak_id="RAK", rakdeel_name="B")
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[
            first,
            second,
            Rakdeel(rak_id="RAK", rakdeel_name="C"),
        ],
        rakdeel_infos=[
            RakdeelInfo(
                rak_id="RAK",
                rakdeel_name="A",
                rakdeel=first,
                bouwjaar=1924,
                lengte_rakdeel=12.5,
                materiaal_bovenbouw=MateriaalBovenbouw.METSELWERK,
                materiaal_onderbouw=MateriaalOnderbouw.HOUT,
                materiaal_fundering=MateriaalFundering.HOUT,
                materiaal_vloer=MateriaalVloer.HOUT,
                onderloopsheidscherm=True,
                waterlijn_tot_bovenkant_vloer_cm=48,
                bovenkant_deksteen_tot_waterlijn_cm=70,
            ),
            RakdeelInfo(
                rak_id="RAK",
                rakdeel_name="B",
                rakdeel=second,
                materiaal_vloer=NietBeschikbaar.NIET_MEETBAAR,
                onderloopsheidscherm=False,
            ),
        ],
    )
    rak.generate_structural_components()

    assert (rak.rakdelen[0].bouwjaar, rak.rakdelen[0].lengte_m_omschrijving) == (1924, 12.5)
    assert [item.rakdeel_name for item in rak.bovenbouwen] == ["A", "B", "C"]
    assert [item.rakdeel_name for item in rak.onderbouwen] == ["A", "B", "C"]
    assert rak.bovenbouwen[0].materiaal is MateriaalBovenbouw.METSELWERK
    assert rak.bovenbouwen[0].bovenkant_deksteen_cm_tov_nap == 30
    assert rak.onderbouwen[0].materiaal is MateriaalOnderbouw.HOUT
    assert rak.onderbouwen[0].materiaal_fundering is MateriaalFundering.HOUT
    assert [(item.rakdeel_name, item.materiaal, item.bovenkant_vloer_cm_tov_nap) for item in rak.vloeren] == [
        ("A", MateriaalVloer.HOUT, 88)
    ]
    assert [item.rakdeel_name for item in rak.onderloopsheidschermen] == ["A"]
    assert all(item.rak_id == "RAK" for item in [*rak.bovenbouwen, *rak.onderbouwen, *rak.vloeren])

    first_result = rak.model_copy(deep=True)
    rak.generate_structural_components()
    assert rak == first_result


def test_individual_structural_generators_preserve_existing_values_and_unassigned_records() -> None:
    """Fill unset fields without replacing actual, unavailable, or unexpected values."""
    error = OnverwachtResultaat(rak_id="RAK", waarde="unknown", details="invalid")
    source = Rakdeel(rak_id="RAK", rakdeel_name="A", bouwjaar=error, lengte_m_omschrijving=7)
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[source],
        rakdeel_infos=[
            RakdeelInfo(
                rak_id="RAK",
                rakdeel_name="A",
                rakdeel=source,
                bouwjaar=1924,
                lengte_rakdeel=12,
                materiaal_bovenbouw=MateriaalBovenbouw.METSELWERK,
                materiaal_onderbouw=MateriaalOnderbouw.HOUT,
                materiaal_fundering=MateriaalFundering.HOUT,
                materiaal_vloer=MateriaalVloer.HOUT,
                onderloopsheidscherm=True,
                nap_tot_bovenkant_vloer_cm=75,
            )
        ],
        bovenbouwen=[
            Bovenbouw(rak_id="RAK", rakdeel_name="A", materiaal=MateriaalBovenbouw.BETON),
            Bovenbouw(rak_id="RAK", rakdeel_name=None, opmerkingen="unassigned"),
        ],
        onderbouwen=[Onderbouw(rak_id="RAK", rakdeel_name="A", materiaal=NietBeschikbaar.NIET_MEETBAAR)],
        vloeren=[Vloer(rak_id="RAK", rakdeel_name="A", materiaal=NietBeschikbaar.LEEG, bovenkant_vloer_cm_tov_nap=12)],
        onderloopsheidschermen=[Onderloopsheidscherm(rak_id="RAK", rakdeel_name="A")],
    )
    rak.generate_rakdeel_fields()
    rak.generate_bovenbouwen()
    rak.generate_onderbouwen()
    rak.generate_vloeren()
    rak.generate_onderloopsheidschermen()

    assert rak.rakdelen[0].bouwjaar == error
    assert rak.rakdelen[0].lengte_m_omschrijving == 7
    assert rak.bovenbouwen[0].materiaal is MateriaalBovenbouw.BETON
    assert rak.bovenbouwen[1].opmerkingen == "unassigned"
    assert rak.onderbouwen[0].materiaal is NietBeschikbaar.NIET_MEETBAAR
    assert rak.onderbouwen[0].materiaal_fundering is MateriaalFundering.HOUT
    assert rak.vloeren[0].materiaal is MateriaalVloer.HOUT
    assert rak.vloeren[0].bovenkant_vloer_cm_tov_nap == 12
    assert len(rak.onderloopsheidschermen) == 1


@pytest.mark.parametrize(
    "problem", ["duplicate_rakdeel", "duplicate_info", "unknown_info", "detached_info", "duplicate_component"]
)
def test_structural_generation_rejects_ambiguous_sources_before_changes(problem: str) -> None:
    """Do not partly enrich data when identifiers cannot be matched safely."""
    source = Rakdeel(rak_id="RAK", rakdeel_name="A")
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[source],
        rakdeel_infos=[RakdeelInfo(rak_id="RAK", rakdeel_name="A", rakdeel=source, bouwjaar=1900)],
    )
    if problem == "duplicate_rakdeel":
        rak.rakdelen.append(Rakdeel(rak_id="RAK", rakdeel_name="A"))
    elif problem == "duplicate_info":
        rak.rakdeel_infos.append(RakdeelInfo(rak_id="RAK", rakdeel_name="A", rakdeel=source))
    elif problem == "unknown_info":
        other = Rakdeel(rak_id="RAK", rakdeel_name="other")
        rak.rakdeel_infos.append(RakdeelInfo(rak_id="RAK", rakdeel_name="other", rakdeel=other))
    elif problem == "detached_info":
        rak.rakdeel_infos[0].rakdeel = Rakdeel(rak_id="RAK", rakdeel_name="A", omschrijving="different")
    else:
        rak.vloeren = [Vloer(rak_id="RAK", rakdeel_name="A", materiaal="Hout") for _ in range(2)]
    before = rak.model_copy(deep=True)
    with pytest.raises(ValueError, match="rakdeel_name"):
        rak.generate_structural_components()
    assert rak == before


@pytest.mark.parametrize("serialized", ["json", "python"])
def test_deserialized_rakdeel_info_reuses_source_for_structural_generation(serialized: str) -> None:
    """Reconnect duplicate serialized source data to the rak's actual source object."""
    source = Rakdeel(rak_id="RAK", rakdeel_name="A", omschrijving="source")
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=1,
        rakdelen=[source],
        rakdeel_infos=[RakdeelInfo(rak_id="RAK", rakdeel_name="A", rakdeel=source, bouwjaar=1900)],
    )
    restored = (
        Rak.model_validate_json(rak.model_dump_json())
        if serialized == "json"
        else Rak.model_validate(rak.model_dump())
    )
    assert restored.rakdeel_infos[0].rakdeel is restored.rakdelen[0]
    restored.generate_structural_components()
    assert restored.rakdelen[0].bouwjaar == 1900
    assert restored.rakdeel_infos[0].rakdeel.bouwjaar == 1900


@pytest.mark.parametrize("field", ["rak_id", "rakdeel_name"])
def test_structural_generation_rejects_changed_info_identifiers(field: str) -> None:
    """Do not modify structural records when a source link was made inconsistent."""
    source = Rakdeel(rak_id="RAK", rakdeel_name="A")
    info = RakdeelInfo(rak_id="RAK", rakdeel_name="A", rakdeel=source, bouwjaar=1900)
    rak = Rak(raknaam="RAK", totale_lengte_m=1, rakdelen=[source], rakdeel_infos=[info])
    setattr(info, field, "other")
    with pytest.raises(ValueError, match="conflicting|conflict"):
        rak.generate_structural_components()
    assert source.bouwjaar is None
    assert rak.bovenbouwen == []


@pytest.mark.parametrize(
    ("fields", "expected_floor", "expected_coping"),
    [
        ({"nap_tot_bovenkant_vloer_cm": 100, "waterlijn_tot_bovenkant_vloer_cm": 48}, 100, None),
        (
            {"onderzijde_constructie_nap_cm": 132, "afstand_onderzijde_constructie_tot_bovenkant_vloer_cm": 24},
            108,
            None,
        ),
        ({"waterlijn_tot_bovenkant_vloer_cm": 48, "bovenkant_deksteen_tot_waterlijn_cm": 70}, 88, 30),
        ({"bovenkant_deksteen_tot_nap_cm": 90, "bovenkant_deksteen_tot_waterlijn_cm": 70}, None, 90),
        ({}, None, None),
    ],
)
def test_classified_height_calculations_follow_legacy_precedence(
    fields: dict[str, int], expected_floor: float | None, expected_coping: float | None
) -> None:
    """Use the same NAP and water-level conversions as the existing workflow."""
    source = Rakdeel(rak_id="RAK", rakdeel_name="A")
    info = RakdeelInfo(rak_id="RAK", rakdeel_name="A", rakdeel=source, **fields)
    assert info.bovenkant_vloer_cm == expected_floor
    assert info.bovenkant_deksteen_cm == expected_coping


def _description(text: str, *, codering: str = "GB32") -> GebrekOmschrijving:
    """Create a source description."""
    return GebrekOmschrijving(
        rak_id="RAK",
        rakdeel_name="Deel 2",
        model_pad="bovenbouw/metselwerk",
        codering=codering,
        omschrijving=text,
        figuurnummer="5",
        bron="rapport",
        pagina=40,
    )


def test_classification_preserves_source_identity_for_duplicate_codes_and_multiple_results(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Attach the exact source to each defect, even when identifiers are duplicated."""
    first = _description("Twee gebreken.")
    second = _description("Houtscheur.")
    no_defect = _description("Geen gebrek.", codering="GB33")
    rak = Rak(raknaam="RAK", totale_lengte_m=10, gebreksomschrijvingen=[first, second, no_defect])
    prompts: list[str] = []

    def extract(
        response_model: type[T],
        system_prompt: str,
        omschrijving: str,
        client: AzureOpenAI | None,
        use_cache: bool,
    ) -> T:
        prompts.append(omschrijving)
        assert system_prompt == classificatie.GEBREK_PROMPT
        assert client is None
        assert not use_cache
        if omschrijving.endswith("Twee gebreken."):
            items = [{"kind": "ScheurMetselwerk", "lengte_cm": 12}, {"kind": "GrondVoerendGat", "breedte_cm": 4}]
        elif omschrijving.endswith("Houtscheur."):
            items = [{"kind": "ScheurHout", "diepte_cm": 3}]
        else:
            items = []
        return response_model.model_validate({"items": items})

    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)
    rak.classify_gebreken(use_cache=False)

    assert set(prompts) == {
        "Codering: GB32\nOmschrijving: Twee gebreken.",
        "Codering: GB32\nOmschrijving: Houtscheur.",
        "Codering: GB33\nOmschrijving: Geen gebrek.",
    }
    assert [type(item) for item in rak.gebreken] == [ScheurMetselwerk, GrondVoerendGat, ScheurHout]
    assert [item.gebreksomschrijving is first for item in rak.gebreken] == [True, True, False]
    assert rak.gebreken[2].gebreksomschrijving is second
    assert all(item.rak_id == "RAK" and item.rakdeel_name == "Deel 2" for item in rak.gebreken)
    assert all(item.codering == "GB32" and item.model_pad == "bovenbouw/metselwerk" for item in rak.gebreken)
    restored = Rak.model_validate_json(rak.model_dump_json())
    assert restored.gebreken[0].gebreksomschrijving == first
    assert restored.gebreken[2].gebreksomschrijving == second

    database = Database(DatabaseSettings(local_db_file=tmp_path / "classified.sqlite"))
    Base.metadata.create_all(database.engine)
    rak.to_db(database)
    loaded = Rak.from_db("RAK", database)
    assert loaded == rak
    assert loaded.gebreken[0].gebreksomschrijving is loaded.gebreksomschrijvingen[0]
    assert loaded.gebreken[2].gebreksomschrijving is loaded.gebreksomschrijvingen[1]
    database.engine.dispose()


def test_extract_rakdelen_info_preserves_order_identifiers_and_concurrency(monkeypatch: pytest.MonkeyPatch) -> None:
    """Classify construction descriptions concurrently and retain their source identifiers."""
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[
            Rakdeel(rak_id="RAK", rakdeel_name="A", omschrijving="Eerste"),
            Rakdeel(rak_id="RAK", rakdeel_name="B", omschrijving="Tweede"),
        ],
    )
    barrier = Barrier(2)
    expected_client = Mock(spec=AzureOpenAI)

    def extract(
        response_model: type[T],
        system_prompt: str,
        omschrijving: str,
        client: AzureOpenAI | None,
        use_cache: bool,
    ) -> T:
        assert client is expected_client
        assert use_cache
        assert system_prompt == classificatie.RAKDEEL_PROMPT
        assert "rakdeel" not in response_model.model_fields
        barrier.wait(timeout=5)
        return response_model.model_validate({"bouwjaar": 1900 if omschrijving == "Eerste" else 1950})

    monkeypatch.setattr(constants, "MAX_CONCURRENT_THREADS", 2)
    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)
    rak.extract_rakdelen_info(client=expected_client)

    assert [(info.rak_id, info.rakdeel_name, info.bouwjaar) for info in rak.rakdeel_infos] == [
        ("RAK", "A", 1900),
        ("RAK", "B", 1950),
    ]
    assert all(info.rakdeel is source for info, source in zip(rak.rakdeel_infos, rak.rakdelen, strict=True))


@pytest.mark.parametrize("kind", ["gebrek", "rakdeel"])
def test_identical_classification_requests_do_not_overlap(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    """Prevent concurrent access to the same cache entry without dropping source rows."""
    descriptions = [_description("Gelijk."), _description("Gelijk.")]
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[
            Rakdeel(rak_id="RAK", rakdeel_name="A", omschrijving="Gelijk."),
            Rakdeel(rak_id="RAK", rakdeel_name="B", omschrijving="Gelijk."),
        ],
        gebreksomschrijvingen=descriptions,
    )
    guard = Lock()
    second_started = Event()
    active = 0
    maximum_active = 0
    calls = 0

    def extract(
        response_model: type[T],
        system_prompt: str,
        omschrijving: str,
        client: AzureOpenAI | None,
        use_cache: bool,
    ) -> T:
        nonlocal active, maximum_active, calls
        assert system_prompt
        assert omschrijving
        assert client is None and use_cache
        with guard:
            active += 1
            calls += 1
            maximum_active = max(maximum_active, active)
            call_number = calls
        if call_number == 1:
            second_started.wait(timeout=0.25)
        else:
            second_started.set()
        with guard:
            active -= 1
        return response_model.model_validate({"items": [{"kind": "ScheurHout"}]} if kind == "gebrek" else {})

    monkeypatch.setattr(constants, "MAX_CONCURRENT_THREADS", 2)
    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)
    if kind == "gebrek":
        rak.classify_gebreken()
        assert [item.gebreksomschrijving is descriptions[index] for index, item in enumerate(rak.gebreken)] == [
            True,
            True,
        ]
    else:
        rak.extract_rakdelen_info()
        assert [info.rakdeel_name for info in rak.rakdeel_infos] == ["A", "B"]
    assert calls == 2
    assert maximum_active == 1


@pytest.mark.parametrize("kind", ["gebrek", "rakdeel"])
def test_classification_rejects_existing_results_without_calling_the_llm(
    monkeypatch: pytest.MonkeyPatch, kind: str
) -> None:
    """Refuse to replace an already populated result collection."""
    rak = Rak(raknaam="RAK", totale_lengte_m=10)
    if kind == "gebrek":
        rak.gebreken = [ScheurHout(rak_id="RAK")]
        method = rak.classify_gebreken
    else:
        source = Rakdeel(rak_id="RAK", rakdeel_name="A")
        rak.rakdeel_infos = [RakdeelInfo(rak_id="RAK", rakdeel_name="A", rakdeel=source)]
        method = rak.extract_rakdelen_info
    extract = Mock()
    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)

    with pytest.raises(ValueError, match="not empty"):
        method()
    extract.assert_not_called()


@pytest.mark.parametrize("kind", ["gebrek", "rakdeel"])
def test_classification_failure_does_not_store_partial_results(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    """Keep the result collection empty if any extraction fails."""
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[
            Rakdeel(rak_id="RAK", rakdeel_name="A", omschrijving="Eerste"),
            Rakdeel(rak_id="RAK", rakdeel_name="B", omschrijving="Tweede"),
        ],
        gebreksomschrijvingen=[_description("Eerste"), _description("Tweede")],
    )

    def extract(
        response_model: type[T],
        system_prompt: str,
        omschrijving: str,
        client: AzureOpenAI | None,
        use_cache: bool,
    ) -> T:
        assert client is None
        assert use_cache
        assert system_prompt == (classificatie.GEBREK_PROMPT if kind == "gebrek" else classificatie.RAKDEEL_PROMPT)
        if omschrijving.endswith("Tweede"):
            raise RuntimeError("Classification failed")
        return response_model.model_validate({"items": [{"kind": "ScheurHout"}]} if kind == "gebrek" else {})

    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)
    with pytest.raises(RuntimeError, match="Classification failed"):
        if kind == "gebrek":
            rak.classify_gebreken()
        else:
            rak.extract_rakdelen_info()
    assert rak.gebreken == []
    assert rak.rakdeel_infos == []


def test_response_models_exclude_source_fields_and_support_strict_structured_output() -> None:
    """Keep source references out of the LLM schema while enforcing strict objects."""
    models = [
        classificatie.build_gebrek_collection(),
        classificatie._response_model(RakdeelInfo, {"rak_id", "rakdeel_name", "rakdeel"}),
    ]
    for model in models:
        schema = to_strict_json_schema(model)
        for item in [schema, *schema.get("$defs", {}).values()]:
            if item.get("type") == "object":
                assert item["additionalProperties"] is False
                assert (
                    not {"rak_id", "rakdeel_name", "gebreksomschrijving", "rakdeel"}
                    & item.get("properties", {}).keys()
                )


def test_classification_uses_the_shared_llm_helper_with_a_mock_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Run both classifiers through the shared helper without making an API call."""
    monkeypatch.setattr(constants, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(constants, "AZURE_MODEL_NAME", "test-model")
    client = Mock(spec=AzureOpenAI)

    def parse(*, model: str, input: object, text_format: type[T]) -> SimpleNamespace:
        assert model == "test-model"
        assert input
        if text_format.__name__ == "GebrekClassificatie":
            result = text_format.model_validate({"items": [{"kind": "ScheurHout", "diepte_cm": 4}]})
        else:
            result = text_format.model_validate({"bouwjaar": 1900})
        return SimpleNamespace(output_parsed=result)

    client.responses.parse.side_effect = parse
    description = _description("Houtscheur.")
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[Rakdeel(rak_id="RAK", rakdeel_name="A", omschrijving="Constructie uit 1900")],
        gebreksomschrijvingen=[description],
    )
    rak.extract_rakdelen_info(client=client)
    rak.classify_gebreken(client=client)

    assert client.responses.parse.call_count == 2
    assert rak.rakdeel_infos[0].bouwjaar == 1900
    assert isinstance(rak.gebreken[0], ScheurHout)
    assert rak.gebreken[0].gebreksomschrijving is description


def test_invalid_rakdeel_source_does_not_call_the_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not classify an invalid construction description or store partial results."""
    source = Rakdeel(rak_id="RAK", rakdeel_name="A", omschrijving=OnverwachtResultaat(rak_id="RAK", waarde=5))
    rak = Rak(raknaam="RAK", totale_lengte_m=10, rakdelen=[source])
    extract = Mock()
    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)

    with pytest.raises(ValueError, match="invalid rakdeel_name or omschrijving"):
        rak.extract_rakdelen_info()
    assert rak.rakdeel_infos == []
    extract.assert_not_called()


def test_source_description_has_declared_csv_columns() -> None:
    """Keep the CSV identifiers and provenance as declared fields, not just extras."""
    row = pd.Series(
        {
            "rak_id": "RAK",
            "rakdeel_id": "Deel 2",
            "model_pad": "rakdeel",
            "codering": "GB32",
            "omschrijving": "Scheur",
            "figuurnummer": "5",
            "bron": "rapport",
            "pagina": 40,
            "bron_rij": "GB32 | Scheur",
        }
    )
    description = GebrekOmschrijving.from_nomic_df_row(row)
    assert set(row.rename(index={"rakdeel_id": "rakdeel_name"}).index) <= set(GebrekOmschrijving.model_fields)
    assert description.rakdeel_name == "Deel 2"
    assert description.pagina == 40
    assert description.bron_rij == "GB32 | Scheur"
