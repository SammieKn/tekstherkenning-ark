"""Tests for the standalone defect-classification CLI."""

import os
import sys
from pathlib import Path
from threading import Barrier, Event
from types import SimpleNamespace
from typing import BinaryIO

import pandas as pd
import pytest
from openpyxl import Workbook, load_workbook

from scripts import classificeer_gebreken
from tekstherkenning_ark import constants
from tekstherkenning_ark.llm_classifier import GEBREK_PROMPT
from tekstherkenning_ark.models.gebrek import Gebrek, GrondVoerendGat, ScheurMetselwerk, VloerBeschadigd


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_cli_classifies_raw_input_and_exports_defect_sheets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extension: str
) -> None:
    """Preserve source data, multiple defects, and descriptions without defects."""
    input_path = tmp_path / f"bron.{extension}"
    output_path = tmp_path / "uitvoer.xlsx"
    source = pd.DataFrame(
        [
            {"codering": "001", "omschrijving": "Scheur en grondvoerend gat.", "bron": "inspectie"},
            {"codering": "GB2", "omschrijving": "Geen gebrek.", "bron": "inspectie"},
        ]
    )
    if extension == "csv":
        source.to_csv(input_path, index=False)
    else:
        source.to_excel(input_path, index=False)

    calls = []

    def classify(parent: type[Gebrek], prompt: str, text: str) -> list[Gebrek]:
        calls.append((parent, prompt, text))
        if "001" in text:
            return [ScheurMetselwerk(lengte_cm=10), GrondVoerendGat(breedte_cm=4)]
        return []

    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", classify)
    monkeypatch.setattr(sys, "argv", ["classificeer_gebreken.py", str(input_path), "--output", str(output_path)])
    classificeer_gebreken.main()

    assert set(calls) == {
        (Gebrek, GEBREK_PROMPT, "Codering: 001\nOmschrijving: Scheur en grondvoerend gat."),
        (Gebrek, GEBREK_PROMPT, "Codering: GB2\nOmschrijving: Geen gebrek."),
    }
    with pd.ExcelFile(output_path) as workbook:
        assert set(workbook.sheet_names) == {"gebreken", "gebreken_ScheurMetselwerk", "gebreken_GrondVoerendGat"}
        combined = pd.read_excel(workbook, sheet_name="gebreken", keep_default_na=False, dtype={"codering": str})
        cracks = pd.read_excel(workbook, sheet_name="gebreken_ScheurMetselwerk", keep_default_na=False)
        holes = pd.read_excel(workbook, sheet_name="gebreken_GrondVoerendGat", keep_default_na=False)
    assert combined["codering"].tolist() == ["001", "001", "GB2"]
    assert combined["gebrek_type"].tolist() == ["ScheurMetselwerk", "GrondVoerendGat", ""]
    assert combined["bron"].tolist() == ["inspectie", "inspectie", "inspectie"]
    assert cracks.loc[0, "lengte_cm"] == 10
    assert holes.loc[0, "breedte_cm"] == 4
    assert "gebrek_type" not in cracks.columns


def test_classification_runs_concurrently_preserving_order_and_reusing_duplicate_results(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Run distinct inputs concurrently and attach results to every source row in order."""
    frame = pd.DataFrame(
        [
            {"codering": "GB1", "omschrijving": "Eerste.", "bron": "A"},
            {"codering": "GB2", "omschrijving": "Tweede.", "bron": "B"},
            {"codering": "GB1", "omschrijving": "Eerste.", "bron": "C"},
        ]
    )
    barrier = Barrier(2)
    second_finished = Event()
    calls = []

    def classify(parent: type[Gebrek], prompt: str, text: str) -> list[Gebrek]:
        calls.append(text)
        barrier.wait(timeout=5)
        if "GB1" in text:
            assert second_finished.wait(timeout=5)
            return [ScheurMetselwerk(lengte_cm=10)]
        second_finished.set()
        return [ScheurMetselwerk(lengte_cm=20)]

    monkeypatch.setattr(constants, "MAX_CONCURRENT_THREADS", 2)
    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", classify)
    rows = classificeer_gebreken.classify_descriptions(frame)

    assert len(calls) == 2
    assert [row["bron"] for row in rows] == ["A", "B", "C"]
    assert [row["lengte_cm"] for row in rows] == [10, 20, 10]


def test_cli_exports_classified_floor_damage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Export a floor defect in the combined and type-specific sheets."""
    input_path = tmp_path / "bron.csv"
    output_path = tmp_path / "uitvoer.xlsx"
    pd.DataFrame([{"codering": "GB1", "omschrijving": "Houten vloer gescheurd."}]).to_csv(input_path, index=False)
    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", lambda *_args: [VloerBeschadigd()])

    classificeer_gebreken.export_classifications(input_path, output_path)

    with pd.ExcelFile(output_path) as workbook:
        combined = pd.read_excel(workbook, sheet_name="gebreken")
        floor_rows = pd.read_excel(workbook, sheet_name="gebreken_VloerBeschadigd")
    assert combined["gebrek_type"].tolist() == ["VloerBeschadigd"]
    assert floor_rows["omschrijving"].tolist() == ["Houten vloer gescheurd."]
    assert floor_rows["is_beschadigd"].tolist() == [True]


def test_excel_sheet_selection_and_conflicting_source_columns_are_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Read the selected sheet and preserve source columns that overlap result fields."""
    input_path = tmp_path / "bron.xlsx"
    output_path = tmp_path / "uitvoer.xlsx"
    with pd.ExcelWriter(input_path) as writer:
        pd.DataFrame({"ander": ["geen bron"]}).to_excel(writer, sheet_name="ander", index=False)
        pd.DataFrame(
            [{"codering": "GB1", "omschrijving": "Scheur.", "kind": "bronwaarde", "nomic_kind": "bestaand"}]
        ).to_excel(writer, sheet_name="invoer", index=False)
    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", lambda *_args: [ScheurMetselwerk()])

    classificeer_gebreken.export_classifications(input_path, output_path, sheet="invoer")

    result = pd.read_excel(output_path, sheet_name="gebreken")
    assert result.loc[0, "kind"] == "ScheurMetselwerk"
    assert result.loc[0, "nomic_kind"] == "bestaand"
    assert result.loc[0, "nomic_kind_2"] == "bronwaarde"


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_source_text_round_trips_as_literal_with_line_breaks_and_leading_zeroes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extension: str
) -> None:
    """Keep source text unchanged in both the combined and type-specific sheets."""
    input_path = tmp_path / f"bron.{extension}"
    output_path = tmp_path / "uitvoer.xlsx"
    source = {
        "codering": "GB1",
        "omschrijving": "=1+1\nTweede regel",
        "figuurnummer": "001",
        "bron": "=2+2",
        "opmerking": "NietBeschikbaar.LEEG",
    }
    if extension == "csv":
        pd.DataFrame([source]).to_csv(input_path, index=False)
    else:
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.append(list(source))
        worksheet.append(list(source.values()))
        for cell in worksheet[2]:
            if cell.data_type == "f":
                cell.data_type = "s"
        workbook.save(input_path)
        workbook.close()
    calls = []

    def classify(parent: type[Gebrek], prompt: str, text: str) -> list[Gebrek]:
        calls.append(text)
        return [ScheurMetselwerk()]

    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", classify)
    classificeer_gebreken.export_classifications(input_path, output_path)

    assert calls == ["Codering: GB1\nOmschrijving: =1+1\nTweede regel"]
    workbook = load_workbook(output_path, data_only=True)
    try:
        for sheet_name in ("gebreken", "gebreken_ScheurMetselwerk"):
            sheet = workbook[sheet_name]
            headers = {cell.value: cell.column for cell in sheet[1]}
            for name, value in source.items():
                cell = sheet.cell(row=2, column=headers[name])
                assert cell.value == value
                assert cell.data_type == "s"
    finally:
        workbook.close()


def test_cli_uses_default_output_path_when_not_provided(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Write to the standard export directory using a name based on the input."""
    input_path = tmp_path / "bron.csv"
    pd.DataFrame([{"codering": "GB1", "omschrijving": "Scheur."}]).to_csv(input_path, index=False)
    monkeypatch.setattr(constants, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", lambda *_args: [ScheurMetselwerk()])
    monkeypatch.setattr(sys, "argv", ["classificeer_gebreken.py", str(input_path)])

    classificeer_gebreken.main()

    assert (constants.DATA_DIR / "excel_exports" / "bron_geclassificeerd.xlsx").is_file()


def test_failed_workbook_write_does_not_leave_output_or_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Remove an incomplete temporary workbook when writing fails."""
    input_path = tmp_path / "bron.csv"
    output_path = tmp_path / "uitvoer.xlsx"
    pd.DataFrame([{"codering": "GB1", "omschrijving": "Scheur."}]).to_csv(input_path, index=False)
    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", lambda *_args: [ScheurMetselwerk()])

    def fail_write(_dataframes: dict[str, pd.DataFrame], output: BinaryIO, *, literal_strings: bool = False) -> None:
        output.write(b"incomplete")
        raise OSError("Write failed")

    monkeypatch.setattr(classificeer_gebreken, "write_excel_dataframes", fail_write)
    with pytest.raises(OSError, match="Write failed"):
        classificeer_gebreken.export_classifications(input_path, output_path)
    assert not output_path.exists()
    assert list(tmp_path.iterdir()) == [input_path]


@pytest.mark.parametrize("publication", ["native", "posix"])
def test_output_created_during_workbook_write_is_not_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, publication: str
) -> None:
    """Reject an output file created after workbook writing starts."""
    input_path = tmp_path / "bron.csv"
    output_path = tmp_path / "uitvoer.xlsx"
    pd.DataFrame([{"codering": "GB1", "omschrijving": "Scheur."}]).to_csv(input_path, index=False)
    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", lambda *_args: [ScheurMetselwerk()])
    write = classificeer_gebreken.write_excel_dataframes

    def write_and_race(
        dataframes: dict[str, pd.DataFrame], output: BinaryIO, *, literal_strings: bool = False
    ) -> None:
        write(dataframes, output, literal_strings=literal_strings)
        output_path.write_bytes(b"other file")

    if publication == "posix":
        monkeypatch.setattr(classificeer_gebreken, "os", SimpleNamespace(name="posix", link=os.link))
    monkeypatch.setattr(classificeer_gebreken, "write_excel_dataframes", write_and_race)
    with pytest.raises(FileExistsError):
        classificeer_gebreken.export_classifications(input_path, output_path)
    assert output_path.read_bytes() == b"other file"
    assert set(tmp_path.iterdir()) == {input_path, output_path}


def test_posix_publication_creates_output_without_leaving_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Publish a complete file via the POSIX no-overwrite path."""
    input_path = tmp_path / "bron.csv"
    output_path = tmp_path / "uitvoer.xlsx"
    pd.DataFrame(columns=["codering", "omschrijving"]).to_csv(input_path, index=False)
    monkeypatch.setattr(classificeer_gebreken, "os", SimpleNamespace(name="posix", link=os.link))

    classificeer_gebreken.export_classifications(input_path, output_path)

    assert output_path.is_file()
    assert set(tmp_path.iterdir()) == {input_path, output_path}


@pytest.mark.parametrize("missing", ["codering", "omschrijving"])
def test_missing_required_column_fails_before_classification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    """Report a missing required column without sending data to the LLM."""
    input_path = tmp_path / "bron.csv"
    pd.DataFrame({"codering": ["GB1"], "omschrijving": ["Scheur."]}).drop(columns=missing).to_csv(
        input_path, index=False
    )
    calls = []
    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", lambda *_args: calls.append(True))

    with pytest.raises(ValueError, match=missing):
        classificeer_gebreken.export_classifications(input_path, tmp_path / "uitvoer.xlsx")
    assert calls == []


def test_existing_output_is_not_overwritten_or_classified(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Refuse an existing output before reading or classifying the input."""
    output_path = tmp_path / "uitvoer.xlsx"
    output_path.write_bytes(b"existing")
    monkeypatch.setattr(
        classificeer_gebreken,
        "extract_list_of_models_from_text",
        lambda *_args: pytest.fail("Classification must not run"),
    )

    with pytest.raises(FileExistsError):
        classificeer_gebreken.export_classifications(tmp_path / "bron.csv", output_path)
    assert output_path.read_bytes() == b"existing"


def test_output_created_during_classification_is_not_overwritten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Do not overwrite a file created after the initial output-path check."""
    input_path = tmp_path / "bron.csv"
    output_path = tmp_path / "uitvoer.xlsx"
    pd.DataFrame([{"codering": "GB1", "omschrijving": "Scheur."}]).to_csv(input_path, index=False)

    def classify(*_args: object) -> list[Gebrek]:
        output_path.write_bytes(b"other file")
        return [ScheurMetselwerk()]

    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", classify)
    with pytest.raises(FileExistsError):
        classificeer_gebreken.export_classifications(input_path, output_path)
    assert output_path.read_bytes() == b"other file"


def test_empty_input_produces_an_empty_defect_sheet(tmp_path: Path) -> None:
    """Preserve the expected columns for an input with no rows."""
    input_path = tmp_path / "bron.csv"
    output_path = tmp_path / "uitvoer.xlsx"
    pd.DataFrame(columns=["codering", "omschrijving", "bron"]).to_csv(input_path, index=False)

    classificeer_gebreken.export_classifications(input_path, output_path)

    result = pd.read_excel(output_path, sheet_name="gebreken")
    assert result.empty
    assert result.columns.tolist() == ["codering", "omschrijving", "bron", "gebrek_type"]


def test_classification_error_does_not_create_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Surface classification failures instead of exporting incomplete results."""
    input_path = tmp_path / "bron.csv"
    output_path = tmp_path / "uitvoer.xlsx"
    pd.DataFrame([{"codering": "GB1", "omschrijving": "Scheur."}]).to_csv(input_path, index=False)

    def fail(*_args: object) -> list[Gebrek]:
        raise RuntimeError("Classification failed")

    monkeypatch.setattr(classificeer_gebreken, "extract_list_of_models_from_text", fail)
    with pytest.raises(RuntimeError, match="Classification failed"):
        classificeer_gebreken.export_classifications(input_path, output_path)
    assert not output_path.exists()
