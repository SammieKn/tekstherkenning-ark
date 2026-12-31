"""Tests for importing Nomic dataframe rows into flat Pydantic models."""

import sys
from collections.abc import Iterator
from io import StringIO
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pandas as pd
import pytest
from openai import AzureOpenAI
from pydantic import BaseModel

import tekstherkenning_ark.db as db_module
from scripts import db_rak_to_excel, nomic_csv_statistics
from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import Base
from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar, OnverwachtResultaatType
from tekstherkenning_ark.models_new import (
    Boorweerstandsmeting,
    Bovenbouw,
    GebrekOmschrijving,
    Houtmonster,
    Kesp,
    NomicRecord,
    Onderbouw,
    Onderloopsheidscherm,
    OnverwachtResultaat,
    Paal,
    Rak,
    Rakdeel,
    RakdeelInfo,
    Scheur,
    ToestandOnderdeel,
    Vloer,
    classificatie,
)
from tekstherkenning_ark.models_new.base import NomicCsvMixin
from tekstherkenning_ark.nomic import Nomic, NomicArtifact

PAAL_ROW = {
    "paal_nummer": "P1.1",
    "diameter_haaks": "200",
    "diameter_parallel": "210",
    "diameter_gemiddeld": "205",
    "hoh_afstand_cm": "50",
    "hoh_paalnummer": "P1.2",
    "schoor_graden": "0",
    "schoor_richting": "LR",
    "afstand_frontwand_cm": "'-15",
    "is_scheefstand": "false",
    "is_paalbreuk": "ja",
    "is_aantasting": "",
    "aansluiting_status": "G",
    "positionering_aansluiting_cm": "",
}
KESP_ROW = {
    "kesp_nummer": "K1",
    "hoogte_cm": "20",
    "breedte_cm": "24",
    "hoek_tov_lengte_as_graden": "90",
    "lengte_uitstekend_deel_cm": "NVT",
    "mate_inknijping_cm": "0",
    "indrukking_paal_in_kesp": "false",
    "is_opsluitklos_aanwezig": "false",
    "is_opsluitklos_aangetast": "NVT",
    "is_vervormd": "false",
    "is_aangetast": "true",
}
HOUTMONSTER_ROW = {
    "codering": "CONSTRUCTIE A",
    "rak_code": "TESTRAK",
    "paal_nummer": "P1.1",
    "houtmonster_code": "HM1",
    "diameter_paal_ter_hoogte_houtmonster_mm": "NM",
    "hoogte_onder_nap_cm": "'-62",
    "hoogte_tov_onderzijde_fundering_cm": "",
    "is_wankant_aanwezig": "ja",
    "datum_monstername": "",
    "is_aangetast": "nee",
    "stichtingjaar": "",
}
BOOR_ROW = {
    "codering": "BM1",
    "rak_code": "TESTRAK",
    "paal_nummer": "P1.1",
    "bma_nummer": "18",
    "diameter_paal_mm": "240",
    "hoogte_onder_nap_cm": "108",
    "hoogte_tov_onderzijde_fundering_cm": "15",
    "datum_meting": "2025-01-15",
    "resultaat_tekst": "",
    "pagina": "28",
    "bron": "rapport",
    "bron_rij": "bronrij",
}

CASES = [
    (Rak, {"raknaam": "TESTRAK", "totale_lengte_m": "12.5"}, "totale_lengte_m", 12.5),
    (Rakdeel, {"omschrijving": "Houten constructie"}, "omschrijving", "Houten constructie"),
    (Paal, PAAL_ROW, "afstand_frontwand_cm", -15),
    (Kesp, KESP_ROW, "lengte_uitstekend_deel_cm", NietBeschikbaar.NIET_VAN_TOEPASSING),
    (Houtmonster, HOUTMONSTER_ROW, "diameter_paal_ter_hoogte_houtmonster_mm", NietBeschikbaar.NIET_MEETBAAR),
    (Boorweerstandsmeting, BOOR_ROW, "pagina", 28),
    (
        GebrekOmschrijving,
        {"codering": "GB1", "omschrijving": "Scheur", "figuurnummer": ""},
        "codering",
        "GB1",
    ),
    (ToestandOnderdeel, {"onderdeel": " Metselwerk ", "aangetast": "ja"}, "constructie_onderdeel", "Metselwerk"),
    (NomicRecord, {"tabel": "palen", "rijen_gevonden": 3}, "tabel", "palen"),
]


@pytest.mark.parametrize(("model_type", "source", "field", "expected"), CASES)
def test_source_models_import_rows_and_dataframes(
    model_type: type[Any], source: dict[str, Any], field: str, expected: object
) -> None:
    """Keep row order, source identifiers, source metadata, and parsed values."""
    data = {**source, "rak_id": "TESTRAK", "rakdeel_id": "Constructie A", "bron_extra": "bron"}
    frame = pd.DataFrame([data, data])
    assert issubclass(model_type, NomicCsvMixin)
    single = model_type.from_nomic_df_row(frame.iloc[0])
    records = model_type.from_nomic_df(frame)

    assert len(records) == 2
    for record in [single, *records]:
        assert isinstance(record, model_type)
        assert getattr(record, field) == expected
        assert record.rak_id == "TESTRAK"
        assert record.rakdeel_name == "Constructie A"
        assert record.bron_extra == "bron"
        assert model_type.model_validate_json(record.model_dump_json()) == record
    assert model_type.from_nomic_df(frame.iloc[:0]) == []


@pytest.mark.parametrize(("model_type", "source"), [(model, source) for model, source, _, _ in CASES])
def test_source_csv_columns_are_declared(model_type: type[Any], source: dict[str, Any]) -> None:
    """Expose source columns as declared fields rather than only allowing extras."""
    assert set(source) <= set(model_type.model_fields)
    if model_type is not Rak:
        assert {"rak_id", "rakdeel_name", "bron", "bron_rij", "pagina"} <= set(model_type.model_fields)


@pytest.mark.parametrize(
    "source",
    [
        {"raknaam": "RAK", "rapportnummer": "R1", "totale_lengte_m": 42.5, "aantal_rakdelen": 2},
        {"tabel": "palen", "rijen_gevonden": 2, "rijen_verwacht": "onbekend", "status": "ok"},
        {"tabel": "palen", "veld": "diameter", "origineel": 150, "nieuw": 200, "bron": "rapport", "pagina": 1},
    ],
)
def test_auxiliary_records_declare_and_preserve_source_columns(source: dict[str, Any]) -> None:
    """Preserve document, summary, and change values as explicit NomicRecord fields."""
    assert set(source) <= set(NomicRecord.model_fields)
    record = NomicRecord.from_nomic_df_row(pd.Series({**source, "rak_id": "RAK"}))
    assert record.model_dump(exclude_none=True) == {**source, "rak_id": "RAK"}


@pytest.mark.parametrize(
    "model_type", [Bovenbouw, Onderbouw, Onderloopsheidscherm, Vloer, RakdeelInfo, Scheur, OnverwachtResultaat]
)
def test_derived_models_do_not_expose_nomic_csv_import(model_type: type[Any]) -> None:
    """Keep the CSV mixin limited to models backed by source tables."""
    assert not issubclass(model_type, NomicCsvMixin)
    assert not hasattr(model_type, "from_nomic_df")


def test_kespen_csv_imports_values_and_calls_row_constructor(monkeypatch: pytest.MonkeyPatch) -> None:
    """Parse CSV boolean and NVT values through the per-row constructor."""
    csv = StringIO(
        "rak_id,rakdeel_id,kesp_nummer,hoogte_cm,breedte_cm,hoek_tov_lengte_as_graden,"
        "lengte_uitstekend_deel_cm,mate_inknijping_cm,indrukking_paal_in_kesp,"
        "is_opsluitklos_aanwezig,is_opsluitklos_aangetast,is_vervormd,is_aangetast\n"
        "JLK0102,Constructie A,K1,20,24,90,33,0,false,false,NVT,false,true\n"
        "JLK0102,Constructie A,K2,20,24,90,NVT,0,false,false,NVT,true,true\n"
    )
    frame = pd.read_csv(csv, dtype=str, keep_default_na=False)
    parse_row = Mock(wraps=Kesp.from_nomic_df_row)
    monkeypatch.setattr(Kesp, "from_nomic_df_row", parse_row)

    kespen = Kesp.from_nomic_df(frame)

    assert parse_row.call_count == 2
    assert [kesp.kesp_nummer for kesp in kespen] == ["K1", "K2"]
    assert kespen[0].is_aangetast is True
    assert kespen[1].lengte_uitstekend_deel_cm is NietBeschikbaar.NIET_VAN_TOEPASSING
    assert kespen[1].rakdeel_name == "Constructie A"


def test_unavailable_values_and_invalid_values_remain_distinguishable(caplog: pytest.LogCaptureFixture) -> None:
    """Preserve unavailable markers separately from invalid source values."""
    frame = pd.DataFrame(
        [
            {**PAAL_ROW, "rak_id": "TESTRAK", "aansluiting_status": "", "diameter_haaks": "onbekende waarde"},
            {**PAAL_ROW, "rak_id": "TESTRAK", "aansluiting_status": "NM", "is_aantasting": "onduidelijk"},
        ]
    )
    first, second = Paal.from_nomic_df(frame)

    assert first.aansluiting_status is NietBeschikbaar.LEEG
    assert second.aansluiting_status is AansluitingStatus.NIET_MEETBAAR
    assert isinstance(first.diameter_haaks, OnverwachtResultaat)
    assert first.diameter_haaks.waarde == "onbekende waarde"
    assert first.diameter_haaks.onverwacht_resultaat_type is OnverwachtResultaatType.INCORRECT_TYPE
    assert "diameter_haaks" in first.diameter_haaks.details
    assert isinstance(second.is_aantasting, OnverwachtResultaat)
    assert second.is_aantasting.waarde == "onduidelijk"
    assert "diameter_haaks" in caplog.text
    assert "is_aantasting" in caplog.text


def test_houtmonster_import_preserves_unavailable_and_missing_values() -> None:
    """Distinguish unavailable measurements from missing optional values."""
    sample = Houtmonster.from_nomic_df_row(pd.Series({**HOUTMONSTER_ROW, "rak_id": "TESTRAK"}))

    assert sample.diameter_paal_ter_hoogte_houtmonster_mm is NietBeschikbaar.NIET_MEETBAAR
    assert sample.hoogte_onder_nap_cm == -62
    assert sample.hoogte_tov_onderzijde_fundering_cm is None
    assert sample.datum_monstername is None
    assert sample.is_wankant_aanwezig is True


def test_integer_conversion_preserves_precision_and_rejects_fractional_values() -> None:
    """Keep exact integer values and record invalid fractional measurements."""
    kesp = Kesp.from_nomic_df_row(
        pd.Series({**KESP_ROW, "rak_id": "TESTRAK", "hoogte_cm": "20.5", "breedte_cm": "9007199254740993"})
    )

    assert isinstance(kesp.hoogte_cm, OnverwachtResultaat)
    assert kesp.hoogte_cm.waarde == "20.5"
    assert kesp.breedte_cm == 9007199254740993


def test_missing_values_and_invalid_schema_are_handled_explicitly() -> None:
    """Normalize pandas missing values and reject ambiguous or missing columns."""
    record = NomicRecord.from_nomic_df_row(
        pd.Series({"rak_id": "TESTRAK", "rakdeel_id": float("nan"), "bron": float("nan")})
    )
    assert record.rakdeel_name is None
    assert record.model_dump()["bron"] is None

    ambiguous = pd.Series({"rak_id": "TESTRAK", "rakdeel_id": "A", "rakdeel_name": "B"})
    with pytest.raises(ValueError, match="columns must be unique"):
        NomicRecord.from_nomic_df_row(ambiguous)

    duplicate = pd.DataFrame([["K1", "K2"]], columns=["kesp_nummer", "kesp_nummer"])
    with pytest.raises(ValueError, match="columns must be unique"):
        Kesp.from_nomic_df(duplicate)
    with pytest.raises(ValueError, match="columns must be unique"):
        Kesp.from_nomic_df_row(duplicate.iloc[0])
    with pytest.raises(KeyError, match="hoogte_cm"):
        Kesp.from_nomic_df_row(pd.Series({"rak_id": "TESTRAK", "kesp_nummer": "K1"}))


@pytest.fixture
def nomic_run(tmp_path: Path) -> Nomic:
    """Create a Nomic run with local source tables."""
    identifiers = {"rak_id": "TESTRAK", "rakdeel_id": "Constructie A"}
    tables = {
        "rakken.csv": [{"raknaam": "TESTRAK", "totale_lengte_m": "12.5", "opmerkingen": "notitie"}],
        "constructieomschrijvingen.csv": [{**identifiers, "omschrijving": "Houten constructie"}],
        "palen.csv": [
            {**identifiers, **PAAL_ROW},
            {**identifiers, **PAAL_ROW, "rakdeel_id": "Onbekend", "paal_nummer": "P9.1"},
        ],
        "kespen.csv": [{**identifiers, **KESP_ROW}],
        "houtmonsters.csv": [{**identifiers, **HOUTMONSTER_ROW}],
        "boorweerstandsmetingen.csv": [{"rakdeel_id": "Constructie A", **BOOR_ROW}],
        "gebrekomschrijvingen.csv": [
            {
                **identifiers,
                "model_pad": "onderbouw/palen",
                "codering": "GB1",
                "omschrijving": "Scheur",
                "figuurnummer": "",
            }
        ],
        "toestandsbepalingen.csv": [{**identifiers, "onderdeel": " Metselwerk ", "aangetast": "ja"}],
        "document.csv": [{"raknaam": "TESTRAK", "rapportnummer": "R1"}],
        "samenvatting.csv": [{**identifiers, "tabel": "palen", "rijen_gevonden": "2"}],
        "wijzigingen.csv": [{"tabel": "palen", "veld": "diameter", "nieuw": "200"}],
    }
    for filename, rows in tables.items():
        pd.DataFrame(rows).to_csv(tmp_path / filename, index=False, sep=";")
    return Nomic.from_csvs(tmp_path)


def test_rak_from_nomic_loads_all_source_artifacts(nomic_run: Nomic, tmp_path: Path) -> None:
    """Assemble flat lists from artifacts, including unmatched source identifiers."""
    for artifact in nomic_run.artifacts:
        if artifact.name == "rakken":
            artifact.name = "RAKKEN.CSV"
        elif artifact.name == "palen":
            artifact.name = "Palen from metadata"
        elif artifact.name == "kespen":
            assert artifact.csv_path is not None
            renamed = artifact.csv_path.with_name("exported-kespen.csv")
            artifact.csv_path.rename(renamed)
            artifact.csv_path = renamed
    nomic_run.artifacts.append(NomicArtifact(id="schema", name="palen", type="TABLE_SCHEMA"))
    nomic_run.output_folder = tmp_path / "not-the-artifact-directory"

    rak = Rak.from_nomic(nomic_run)

    assert rak.raknaam == "TESTRAK"
    assert rak.totale_lengte_m == 12.5
    assert rak.opmerkingen == "notitie"
    assert [item.rakdeel_name for item in rak.rakdelen] == ["Constructie A"]
    assert [item.paal_nummer for item in rak.palen] == ["P1.1", "P9.1"]
    assert rak.palen[1].rakdeel_name == "Onbekend"
    assert [item.kesp_nummer for item in rak.kespen] == ["K1"]
    assert [item.houtmonster_code for item in rak.houtmonsters] == ["HM1"]
    assert [item.bma_nummer for item in rak.boorweerstandsmetingen] == ["18"]
    assert [item.codering for item in rak.gebreksomschrijvingen] == ["GB1"]
    assert [item.constructie_onderdeel for item in rak.toestand_onderdelen] == ["Metselwerk"]
    assert all(record.rak_id == "TESTRAK" for record in rak.boorweerstandsmetingen)
    assert not rak.rakdeel_infos
    assert not rak.gebreken


def test_imported_rak_round_trips_without_nomic_context(nomic_run: Nomic, tmp_path: Path) -> None:
    """Persist imported records, including rows whose CSV lacked a rak_id."""
    rak = Rak.from_nomic(nomic_run)
    database = Database(DatabaseSettings(local_db_file=tmp_path / "imported.sqlite"))
    Base.metadata.create_all(database.engine)
    rak.to_db(database)
    assert Rak.from_db("TESTRAK", database) == rak
    database.engine.dispose()


def test_rak_from_nomic_allows_absent_optional_artifacts(nomic_run: Nomic) -> None:
    """Leave optional collections empty when their tables are absent."""
    optional = {"houtmonsters", "boorweerstandsmetingen", "document", "samenvatting", "wijzigingen"}
    nomic_run.artifacts = [artifact for artifact in nomic_run.artifacts if artifact.name not in optional]

    rak = Rak.from_nomic(nomic_run)

    assert not rak.houtmonsters
    assert not rak.boorweerstandsmetingen
    assert len(rak.palen) == 2


def test_rak_from_nomic_loads_an_empty_required_table(nomic_run: Nomic) -> None:
    """Keep an empty required table as an empty collection."""
    artifact = next(item for item in nomic_run.artifacts if item.name == "palen")
    assert artifact.csv_path is not None
    pd.read_csv(artifact.csv_path, sep=";").iloc[:0].to_csv(artifact.csv_path, sep=";", index=False)
    rak = Rak.from_nomic(nomic_run)
    assert rak.palen == []
    assert len(rak.kespen) == 1


def test_rak_from_nomic_rejects_conflicting_identifiers(nomic_run: Nomic) -> None:
    """Do not associate a source row with a different rak."""
    artifact = next(item for item in nomic_run.artifacts if item.name == "palen")
    assert artifact.csv_path is not None
    frame = pd.read_csv(artifact.csv_path, sep=";")
    frame.loc[0, "rak_id"] = "OTHER"
    frame.to_csv(artifact.csv_path, index=False, sep=";")
    with pytest.raises(ValueError, match="Conflicting rak_id"):
        Rak.from_nomic(nomic_run)


@pytest.mark.parametrize(
    "missing",
    ["rakken", "constructieomschrijvingen", "palen", "kespen", "gebrekomschrijvingen", "toestandsbepalingen"],
)
def test_rak_from_nomic_rejects_missing_required_artifacts(nomic_run: Nomic, missing: str) -> None:
    """Report each missing required table rather than silently dropping it."""
    nomic_run.artifacts = [artifact for artifact in nomic_run.artifacts if artifact.name != missing]
    with pytest.raises(ValueError, match=missing):
        Rak.from_nomic(nomic_run)


@pytest.mark.parametrize(
    ("contents", "message"),
    [
        ("raknaam;totale_lengte_m\n", "exactly one rak"),
        ("raknaam;totale_lengte_m\nA;1\nB;2\n", "exactly one rak"),
        ("raknaam;totale_lengte_m\n;1\n", "raknaam.*must not be empty"),
    ],
)
def test_rak_from_nomic_rejects_invalid_rakken_table(nomic_run: Nomic, contents: str, message: str) -> None:
    """Require one named rak in the source rakken table."""
    artifact = next(item for item in nomic_run.artifacts if item.name == "rakken")
    assert artifact.csv_path is not None
    artifact.csv_path.write_text(contents, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        Rak.from_nomic(nomic_run)


def test_rak_from_nomic_rejects_ambiguous_artifacts(nomic_run: Nomic) -> None:
    """Reject duplicate or conflicting table identities."""
    artifact = next(item for item in nomic_run.artifacts if item.name == "palen")
    nomic_run.artifacts.append(artifact.model_copy(deep=True))
    with pytest.raises(ValueError, match="Multiple.*palen.csv"):
        Rak.from_nomic(nomic_run)

    nomic_run.artifacts.pop()
    artifact.name = "kespen"
    with pytest.raises(ValueError, match="conflicts.*palen.csv"):
        Rak.from_nomic(nomic_run)


@pytest.mark.parametrize("missing_path", [True, False])
def test_rak_from_nomic_propagates_unavailable_csv(nomic_run: Nomic, tmp_path: Path, missing_path: bool) -> None:
    """Do not treat an artifact without a readable CSV as an absent optional table."""
    artifact = next(item for item in nomic_run.artifacts if item.name == "houtmonsters")
    artifact.csv_path = None if missing_path else tmp_path / "missing.csv"
    expected_error = ValueError if missing_path else FileNotFoundError
    with pytest.raises(expected_error):
        Rak.from_nomic(nomic_run)


def test_rak_from_nomic_propagates_invalid_source_columns(nomic_run: Nomic) -> None:
    """Surface errors when a present artifact has an invalid source schema."""
    artifact = next(item for item in nomic_run.artifacts if item.name == "kespen")
    assert artifact.csv_path is not None
    artifact.csv_path.write_text("kesp_nummer\nK1\n", encoding="utf-8")
    with pytest.raises(KeyError, match="hoogte_cm"):
        Rak.from_nomic(nomic_run)


def test_rak_from_nomic_warns_about_unknown_tables(nomic_run: Nomic, caplog: pytest.LogCaptureFixture) -> None:
    """Surface table artifacts that have no target collection."""
    nomic_run.artifacts.append(NomicArtifact(id="extra", name="onbekend", type="TABLE"))
    rak = Rak.from_nomic(nomic_run)
    assert rak.raknaam == "TESTRAK"
    assert "onbekend" in caplog.text


@pytest.fixture
def mock_statistics_classifier(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Mock structured LLM responses for the statistics script."""

    def extract(
        response_model: type[BaseModel],
        system_prompt: str,
        omschrijving: str,
        client: AzureOpenAI | None,
        use_cache: bool,
    ) -> BaseModel:
        assert client is None and use_cache
        if response_model.__name__ == "RakdeelInfo":
            assert system_prompt == classificatie.RAKDEEL_PROMPT
            assert omschrijving == "Houten constructie"
            return response_model.model_validate(
                {
                    "bouwjaar": 1900,
                    "lengte_rakdeel": 12.5,
                    "materiaal_bovenbouw": "Metselwerk",
                    "materiaal_onderbouw": "Hout",
                    "materiaal_fundering": "Hout",
                    "materiaal_vloer": "Hout",
                    "onderloopsheidscherm": True,
                }
            )
        assert response_model.__name__ == "GebrekClassificatie"
        assert system_prompt == classificatie.GEBREK_PROMPT
        assert omschrijving == "Codering: GB1\nOmschrijving: Scheur"
        return response_model.model_validate({"items": [{"kind": "ScheurHout", "diepte_cm": 3}]})

    classifier = Mock(side_effect=extract)
    monkeypatch.setattr(classificatie, "extract_model_from_text", classifier)
    return classifier


@pytest.fixture
def statistics_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    """Provide an isolated database using the current model schema."""
    database = Database(DatabaseSettings(use_local_db=True, local_db_file=tmp_path / "statistics.sqlite"))
    Base.metadata.create_all(database.engine)
    monkeypatch.setattr(db_module, "database", database)
    yield database
    database.engine.dispose()


def test_statistics_script_loads_csv_folder_and_reports_source_counts(
    nomic_run: Nomic,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    mock_statistics_classifier: Mock,
    statistics_database: Database,
    tmp_path: Path,
) -> None:
    """Classify, persist and report the records using the CSV raknaam."""
    assert nomic_run.output_folder.name != "TESTRAK"
    monkeypatch.setattr(sys, "argv", ["nomic_csv_statistics.py", str(nomic_run.output_folder)])

    nomic_csv_statistics.main()

    lines = capsys.readouterr().out.splitlines()
    assert "Rak: TESTRAK" in lines
    assert "Rakdelen: 1" in lines
    assert "Rakdeelinfo: 1" in lines
    assert "Bovenbouwen: 1" in lines
    assert "Onderbouwen: 1" in lines
    assert "Vloeren: 1" in lines
    assert "Onderloopsheidschermen: 1" in lines
    assert "Palen: 2" in lines
    assert "Kespen: 1" in lines
    assert "Houtmonsters: 1" in lines
    assert "Boorweerstandsmetingen: 1" in lines
    assert "Gebreksomschrijvingen: 1" in lines
    assert "Gebreken: 1" in lines
    assert "Toestandsbepalingen: 1" in lines
    assert "Rak opgeslagen in de database." in lines
    assert mock_statistics_classifier.call_count == 2
    saved = Rak.from_db("TESTRAK", statistics_database)
    assert len(saved.rakdelen) == 1
    assert len(saved.palen) == 2
    assert len(saved.rakdeel_infos) == 1
    assert saved.rakdeel_infos[0].rakdeel is saved.rakdelen[0]
    assert saved.rakdelen[0].bouwjaar == 1900
    assert saved.bovenbouwen[0].rakdeel_name == "Constructie A"
    assert saved.bovenbouwen[0].materiaal.value == "Metselwerk"
    assert saved.onderbouwen[0].rakdeel_name == "Constructie A"
    assert saved.onderbouwen[0].materiaal_fundering.value == "Hout"
    assert len(saved.gebreken) == 1
    assert saved.gebreken[0].gebreksomschrijving is saved.gebreksomschrijvingen[0]
    output = db_rak_to_excel.export_rak_to_excel(saved, tmp_path / "excel")
    assert pd.read_excel(output, sheet_name="bovenbouwen").iloc[0]["materiaal"] == "Metselwerk"
    assert pd.read_excel(output, sheet_name="onderbouwen").iloc[0]["materiaal_fundering"] == "Hout"
    assert pd.read_excel(output, sheet_name="vloeren").iloc[0]["materiaal"] == "Hout"
    assert pd.read_excel(output, sheet_name="onderloopsheidschermen").iloc[0]["rakdeel_name"] == "Constructie A"


@pytest.mark.usefixtures("mock_statistics_classifier", "statistics_database")
@pytest.mark.parametrize(
    "missing",
    [("houtmonsters.csv",), ("boorweerstandsmetingen.csv",), ("houtmonsters.csv", "boorweerstandsmetingen.csv")],
)
def test_statistics_script_reports_optional_tables_independently(
    nomic_run: Nomic, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], missing: tuple[str, ...]
) -> None:
    """Report zero only for optional tables that are absent."""
    for filename in missing:
        (nomic_run.output_folder / filename).unlink()
    monkeypatch.setattr(sys, "argv", ["nomic_csv_statistics.py", str(nomic_run.output_folder)])

    nomic_csv_statistics.main()

    lines = capsys.readouterr().out.splitlines()
    assert f"Houtmonsters: {0 if 'houtmonsters.csv' in missing else 1}" in lines
    assert f"Boorweerstandsmetingen: {0 if 'boorweerstandsmetingen.csv' in missing else 1}" in lines


@pytest.mark.usefixtures("mock_statistics_classifier", "statistics_database")
def test_statistics_script_rejects_an_existing_rak(
    nomic_run: Nomic, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A second import must fail instead of reporting another successful write."""
    monkeypatch.setattr(sys, "argv", ["nomic_csv_statistics.py", str(nomic_run.output_folder)])
    nomic_csv_statistics.main()
    capsys.readouterr()

    with pytest.raises(ValueError, match="already exists"):
        nomic_csv_statistics.main()

    assert "Rak opgeslagen in de database." not in capsys.readouterr().out.splitlines()


@pytest.mark.usefixtures("mock_statistics_classifier", "statistics_database")
@pytest.mark.parametrize("method", ["extract_rakdelen_info", "classify_gebreken"])
def test_statistics_script_propagates_classification_failures(
    nomic_run: Nomic, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], method: str
) -> None:
    """Do not print successful statistics when either classification step fails."""
    monkeypatch.setattr(sys, "argv", ["nomic_csv_statistics.py", str(nomic_run.output_folder)])
    monkeypatch.setattr(Rak, method, Mock(side_effect=RuntimeError("Classification failed")))

    with pytest.raises(RuntimeError, match="Classification failed"):
        nomic_csv_statistics.main()

    assert "Rak opgeslagen in de database." not in capsys.readouterr().out.splitlines()


@pytest.mark.usefixtures("mock_statistics_classifier")
def test_statistics_script_propagates_database_failure(
    nomic_run: Nomic, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Do not report success when the database write fails."""
    monkeypatch.setattr(sys, "argv", ["nomic_csv_statistics.py", str(nomic_run.output_folder)])
    monkeypatch.setattr(Rak, "to_db", Mock(side_effect=RuntimeError("Database write failed")))

    with pytest.raises(RuntimeError, match="Database write failed"):
        nomic_csv_statistics.main()

    assert "Rak opgeslagen in de database." not in capsys.readouterr().out.splitlines()


def test_statistics_script_reports_missing_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail explicitly when the CSV directory does not exist."""
    monkeypatch.setattr(sys, "argv", ["nomic_csv_statistics.py", str(tmp_path / "ontbreekt")])
    with pytest.raises(FileNotFoundError, match="ontbreekt"):
        nomic_csv_statistics.main()
