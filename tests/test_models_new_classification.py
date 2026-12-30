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
from tekstherkenning_ark.models_new import classificatie
from tekstherkenning_ark.models_new.gebrek import GrondVoerendGat, ScheurHout, ScheurMetselwerk
from tekstherkenning_ark.models_new.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat
from tekstherkenning_ark.models_new.rak import Rak
from tekstherkenning_ark.models_new.rakdeel import Rakdeel
from tekstherkenning_ark.models_new.rakdeel_info import RakdeelInfo

T = TypeVar("T", bound=BaseModel)


def _description(text: str, *, codering: str = "GB32") -> GebrekOmschrijving:
    """Create a source description."""
    return GebrekOmschrijving(
        rak_id="RAK",
        rakdeel_id="Deel 2",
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
    assert all(item.rak_id == "RAK" and item.rakdeel_id == "Deel 2" for item in rak.gebreken)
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
            Rakdeel(rak_id="RAK", rakdeel_id="A", omschrijving="Eerste"),
            Rakdeel(rak_id="RAK", rakdeel_id="B", omschrijving="Tweede"),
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
        barrier.wait(timeout=5)
        return response_model.model_validate({"bouwjaar": 1900 if omschrijving == "Eerste" else 1950})

    monkeypatch.setattr(constants, "MAX_CONCURRENT_THREADS", 2)
    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)
    rak.extract_rakdelen_info(client=expected_client)

    assert [(info.rak_id, info.rakdeel_id, info.bouwjaar) for info in rak.rakdeel_infos] == [
        ("RAK", "A", 1900),
        ("RAK", "B", 1950),
    ]


@pytest.mark.parametrize("kind", ["gebrek", "rakdeel"])
def test_identical_classification_requests_do_not_overlap(monkeypatch: pytest.MonkeyPatch, kind: str) -> None:
    """Prevent concurrent access to the same cache entry without dropping source rows."""
    descriptions = [_description("Gelijk."), _description("Gelijk.")]
    rak = Rak(
        raknaam="RAK",
        totale_lengte_m=10,
        rakdelen=[
            Rakdeel(rak_id="RAK", rakdeel_id="A", omschrijving="Gelijk."),
            Rakdeel(rak_id="RAK", rakdeel_id="B", omschrijving="Gelijk."),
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
        assert [info.rakdeel_id for info in rak.rakdeel_infos] == ["A", "B"]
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
        rak.rakdeel_infos = [RakdeelInfo(rak_id="RAK", rakdeel_id="A")]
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
            Rakdeel(rak_id="RAK", rakdeel_id="A", omschrijving="Eerste"),
            Rakdeel(rak_id="RAK", rakdeel_id="B", omschrijving="Tweede"),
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
        classificatie._response_model(RakdeelInfo, {"rak_id", "rakdeel_id"}),
    ]
    for model in models:
        schema = to_strict_json_schema(model)
        for item in [schema, *schema.get("$defs", {}).values()]:
            if item.get("type") == "object":
                assert item["additionalProperties"] is False
                assert not {"rak_id", "rakdeel_id", "gebreksomschrijving"} & item.get("properties", {}).keys()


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
        rakdelen=[Rakdeel(rak_id="RAK", rakdeel_id="A", omschrijving="Constructie uit 1900")],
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
    source = Rakdeel(rak_id="RAK", rakdeel_id="A", omschrijving=OnverwachtResultaat(rak_id="RAK", waarde=5))
    rak = Rak(raknaam="RAK", totale_lengte_m=10, rakdelen=[source])
    extract = Mock()
    monkeypatch.setattr(classificatie, "extract_model_from_text", extract)

    with pytest.raises(ValueError, match="invalid rakdeel_id or omschrijving"):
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
    assert set(row.index) <= set(GebrekOmschrijving.model_fields)
    assert description.rakdeel_id == "Deel 2"
    assert description.pagina == 40
    assert description.bron_rij == "GB32 | Scheur"
