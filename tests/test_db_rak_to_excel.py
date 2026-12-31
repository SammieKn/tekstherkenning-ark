"""Tests for exporting a database-backed flat Rak."""

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from openpyxl import load_workbook

import tekstherkenning_ark.db as db_module
from scripts import db_rak_to_excel
from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import Base
from tekstherkenning_ark.models_new import (
    Boorweerstandsmeting,
    Bovenbouw,
    GebrekOmschrijving,
    Houtmonster,
    Kesp,
    Onderbouw,
    Onderloopsheidscherm,
    OnverwachtResultaat,
    Paal,
    Rak,
    Rakdeel,
    RakdeelInfo,
    ScheurHout,
    ScheurMetselwerk,
    ToestandOnderdeel,
    Vloer,
)


@pytest.fixture
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Database]:
    """Provide an isolated database using the current model schema."""
    database = Database(DatabaseSettings(use_local_db=True, local_db_file=tmp_path / "test.sqlite"))
    Base.metadata.create_all(database.engine)
    monkeypatch.setattr(db_module, "database", database)
    yield database
    database.engine.dispose()


def _sheet_rows(path: Path, sheet: str) -> list[dict[str, object]]:
    """Read worksheet values with their column names."""
    workbook = load_workbook(path, data_only=False)
    try:
        rows = list(workbook[sheet].values)
        return [dict(zip(rows[0], row, strict=True)) for row in rows[1:]]
    finally:
        workbook.close()


def test_script_exports_persisted_flat_rak_and_linked_defects(
    database: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Write all flat collections and preserve each defect's actual linked source."""
    description = GebrekOmschrijving(
        rak_id="R1", rakdeel_name="A", codering="DUP", omschrijving="=source\none", figuurnummer="1"
    )
    other_description = GebrekOmschrijving(
        rak_id="R1", rakdeel_name="B", codering="DUP", omschrijving="other source", figuurnummer="2"
    )
    unlisted_description = GebrekOmschrijving(
        rak_id="R1", rakdeel_name="A", codering="DUP", omschrijving="unlisted source", figuurnummer="3"
    )
    error = OnverwachtResultaat(rak_id="R1", waarde="bad page", details="invalid")
    source = Rakdeel(rak_id="R1", rakdeel_name="A", omschrijving="Wall")
    rak = Rak(
        raknaam="R1",
        totale_lengte_m=12.5,
        pagina=error,
        custom={"items": [1, 2]},
        rakdelen=[source],
        rakdeel_infos=[RakdeelInfo(rak_id="R1", rakdeel_name="A", rakdeel=source, bouwjaar=1900)],
        bovenbouwen=[Bovenbouw(rak_id="R1", rakdeel_name="A", materiaal="Metselwerk")],
        onderbouwen=[Onderbouw(rak_id="R1", rakdeel_name="A", materiaal="Hout")],
        vloeren=[Vloer(rak_id="R1", rakdeel_name="A", materiaal="Beton")],
        onderloopsheidschermen=[Onderloopsheidscherm(rak_id="R1", rakdeel_name="A", is_meerdere_locaties=True)],
        palen=[
            Paal(
                rak_id="R1",
                rakdeel_name="A",
                paal_nummer="P1",
                diameter_haaks=10,
                diameter_parallel=10,
                diameter_gemiddeld=10,
                hoh_afstand_cm=12,
                hoh_paalnummer="P2",
                schoor_graden=0,
                schoor_richting="LR",
                afstand_frontwand_cm=1,
                is_scheefstand=False,
                is_paalbreuk=True,
                is_aantasting="NVT",
                aansluiting_status="NM",
                positionering_aansluiting_cm="NM",
            )
        ],
        kespen=[
            Kesp(
                rak_id="R1",
                rakdeel_name="A",
                kesp_nummer="K1",
                hoogte_cm=10,
                breedte_cm=11,
                lengte_uitstekend_deel_cm=12,
                is_opsluitklos_aangetast=False,
            )
        ],
        houtmonsters=[
            Houtmonster(
                rak_id="R1", rakdeel_name="A", codering="H1", rak_code="R1", paal_nummer="P1", houtmonster_code="H1"
            )
        ],
        boorweerstandsmetingen=[
            Boorweerstandsmeting(
                rak_id="R1",
                rakdeel_name="A",
                codering="B1",
                rak_code="R1",
                paal_nummer="P1",
                bma_nummer="1",
                diameter_paal_mm=10,
                hoogte_onder_nap_cm=1,
                hoogte_tov_onderzijde_fundering_cm=2,
                datum_meting="2025-01-01",
                resultaat_tekst="",
                bron="source",
                bron_rij="1",
            )
        ],
        gebreksomschrijvingen=[description, other_description],
        gebreken=[
            ScheurHout(rak_id="R1", rakdeel_name="A", gebreksomschrijving=description, diepte_cm=2),
            ScheurMetselwerk(rak_id="R1", rakdeel_name="B", gebreksomschrijving=other_description, lengte_cm=4),
            ScheurHout(rak_id="R1", rakdeel_name="A", diepte_cm=3),
            ScheurHout(rak_id="R1", rakdeel_name="A", gebreksomschrijving=unlisted_description),
        ],
        toestand_onderdelen=[
            ToestandOnderdeel(rak_id="R1", rakdeel_name="A", constructie_onderdeel="vloer", aangetast=True)
        ],
        onverwachte_resultaten=[error],
    )
    rak.to_db(database)
    output_dir = tmp_path / "excel"
    monkeypatch.setattr(sys, "argv", ["db_rak_to_excel.py", "R1", "--output-dir", str(output_dir)])

    db_rak_to_excel.main()

    output = output_dir / "R1.xlsx"
    assert str(output) in capsys.readouterr().out
    workbook = load_workbook(output, data_only=False)
    try:
        assert set(workbook.sheetnames) == {
            "rakken",
            "rakdelen",
            "rakdeel_infos",
            "bovenbouwen",
            "onderbouwen",
            "vloeren",
            "onderloopsheidschermen",
            "palen",
            "kespen",
            "houtmonsters",
            "boorweerstandsmetingen",
            "gebreksomschrijvingen",
            "toestand_onderdelen",
            "onverwachte_resultaten",
            "gebreken",
            "gebreken_ScheurHout",
            "gebreken_ScheurMetselwerk",
        }
        source_sheet = workbook["gebreksomschrijvingen"]
        headers = [cell.value for cell in source_sheet[1]]
        source_cell = source_sheet.cell(row=2, column=headers.index("omschrijving") + 1)
        assert source_cell.value == "=source\none"
        assert source_cell.data_type == "s"
    finally:
        workbook.close()

    rak_row = _sheet_rows(output, "rakken")[0]
    assert rak_row["totale_lengte_m"] == 12.5
    assert json.loads(rak_row["pagina"])["waarde"] == "bad page"
    assert json.loads(rak_row["custom"]) == {"items": [1, 2]}
    assert _sheet_rows(output, "rakdelen")[0]["rakdeel_name"] == "A"
    assert _sheet_rows(output, "rakdeel_infos")[0]["bouwjaar"] == 1900
    assert "rakdeel" not in _sheet_rows(output, "rakdeel_infos")[0]
    assert _sheet_rows(output, "bovenbouwen")[0]["materiaal"] == "Metselwerk"
    assert _sheet_rows(output, "onderbouwen")[0]["materiaal"] == "Hout"
    assert _sheet_rows(output, "vloeren")[0]["materiaal"] == "Beton"
    assert _sheet_rows(output, "onderloopsheidschermen")[0]["is_meerdere_locaties"] is True
    assert _sheet_rows(output, "palen")[0]["paal_nummer"] == "P1"
    assert _sheet_rows(output, "palen")[0]["aansluiting_status"] == "NM"
    assert _sheet_rows(output, "kespen")[0]["kesp_nummer"] == "K1"
    assert _sheet_rows(output, "houtmonsters")[0]["houtmonster_code"] == "H1"
    assert _sheet_rows(output, "boorweerstandsmetingen")[0]["bma_nummer"] == "1"
    assert _sheet_rows(output, "toestand_onderdelen")[0]["aangetast"] is True
    errors = _sheet_rows(output, "onverwachte_resultaten")
    assert errors[0]["waarde"] == "bad page"
    assert (errors[1]["record_tabel"], errors[1]["record_rij"], errors[1]["record_veld"]) == ("rakken", 2, "pagina")
    defects = _sheet_rows(output, "gebreken")
    assert [row["gebrek_type"] for row in defects] == ["ScheurHout", "ScheurMetselwerk", "ScheurHout", "ScheurHout"]
    assert defects[0]["gebreksomschrijving_omschrijving"] == "=source\none"
    assert defects[1]["gebreksomschrijving_omschrijving"] == "other source"
    assert defects[2]["gebreksomschrijving_omschrijving"] is None
    assert defects[3]["gebreksomschrijving_omschrijving"] == "unlisted source"
    assert len(_sheet_rows(output, "gebreken_ScheurHout")) == 3
    assert len(_sheet_rows(output, "gebreken_ScheurMetselwerk")) == 1


def test_script_uses_default_output_and_writes_headers_for_empty_collections(
    database: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Create useful empty sheets without inventing classified records."""
    Rak(raknaam="EMPTY", totale_lengte_m=1).to_db(database)
    monkeypatch.setattr(db_rak_to_excel.constants, "NOMIC_DIR", tmp_path / "nomic")
    monkeypatch.setattr(sys, "argv", ["db_rak_to_excel.py", "EMPTY"])
    db_rak_to_excel.main()
    workbook = load_workbook(tmp_path / "nomic" / "processed" / "EMPTY.xlsx")
    try:
        assert workbook["palen"].max_row == 1
        assert "paal_nummer" in [cell.value for cell in workbook["palen"][1]]
        assert "gebrek_type" in [cell.value for cell in workbook["gebreken"][1]]
        assert "rakdeel" not in [cell.value for cell in workbook["rakdeel_infos"][1]]
        assert not any(name.startswith("gebreken_") for name in workbook.sheetnames)
    finally:
        workbook.close()


def test_export_lists_attached_field_errors_with_their_workbook_locations(database: Database, tmp_path: Path) -> None:
    """Include field errors even when they are not in the standalone results list."""
    rakdeel_error = OnverwachtResultaat(rak_id="R1", waarde="bad year", details="invalid year")
    description_error = OnverwachtResultaat(rak_id="R1", waarde="bad page", details="invalid page")
    source = GebrekOmschrijving(
        rak_id="R1", codering="D", omschrijving="source", figuurnummer="", pagina=description_error
    )
    Rak(
        raknaam="R1",
        totale_lengte_m=1,
        rakdelen=[Rakdeel(rak_id="R1", rakdeel_name="A", bouwjaar=rakdeel_error)],
        gebreken=[
            ScheurHout(rak_id="R1", gebreksomschrijving=source),
            ScheurHout(rak_id="R1", gebreksomschrijving=source),
        ],
    ).to_db(database)
    output = db_rak_to_excel.export_rak_to_excel(Rak.from_db("R1", database), tmp_path / "excel")

    errors = _sheet_rows(output, "onverwachte_resultaten")
    assert [(row["waarde"], row["record_tabel"], row["record_rij"], row["record_veld"]) for row in errors] == [
        ("bad year", "rakdelen", 2, "bouwjaar"),
        ("bad page", "gebreken", 2, "gebreksomschrijving_pagina"),
    ]


def test_script_runs_as_a_command_against_configured_database(database: Database, tmp_path: Path) -> None:
    """Run the actual CLI against a temporary SQLite database."""
    Rak(raknaam="CLI", totale_lengte_m=3).to_db(database)
    output_dir = tmp_path / "cli-output"
    env = os.environ.copy()
    env["USE_LOCAL_DB"] = "true"
    env["LOCAL_DB_FILE"] = str(database.settings.local_db_file)
    result = subprocess.run(
        ["uv", "run", "python", str(Path("scripts") / "db_rak_to_excel.py"), "CLI", "--output-dir", str(output_dir)],
        cwd=Path(__file__).resolve().parent.parent,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    output = output_dir / "CLI.xlsx"
    assert str(output) in result.stdout
    assert _sheet_rows(output, "rakken")[0]["raknaam"] == "CLI"


@pytest.mark.usefixtures("database")
def test_script_fails_for_unknown_rak_without_creating_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not create a workbook when the requested rak is not in the database."""
    output_dir = tmp_path / "excel"
    monkeypatch.setattr(sys, "argv", ["db_rak_to_excel.py", "missing", "--output-dir", str(output_dir)])
    with pytest.raises(LookupError, match="missing"):
        db_rak_to_excel.main()
    assert not output_dir.exists()


def test_export_does_not_replace_an_existing_workbook(tmp_path: Path) -> None:
    """Protect an existing workbook from being overwritten."""
    output = tmp_path / "R1.xlsx"
    output.write_bytes(b"existing workbook")
    rak = Rak(raknaam="R1", totale_lengte_m=1)
    with pytest.raises(FileExistsError, match="R1.xlsx"):
        db_rak_to_excel.export_rak_to_excel(rak, tmp_path)
    assert output.read_bytes() == b"existing workbook"


@pytest.mark.parametrize("name", ["../outside", r"..\outside", ".", ""])
def test_export_rejects_unsafe_rak_filename(tmp_path: Path, name: str) -> None:
    """Do not allow a rak name to escape the selected output directory."""
    with pytest.raises(ValueError, match="raknaam"):
        db_rak_to_excel.export_rak_to_excel(Rak(raknaam=name, totale_lengte_m=1), tmp_path)


def test_export_rejects_defect_source_column_collisions(tmp_path: Path) -> None:
    """Do not silently discard a defect field that collides with its source."""
    description = GebrekOmschrijving(rak_id="R1", codering="D", omschrijving="source", figuurnummer="")
    defect = ScheurHout(rak_id="R1", gebreksomschrijving=description, gebreksomschrijving_omschrijving="other")
    rak = Rak(raknaam="R1", totale_lengte_m=1, gebreken=[defect])
    with pytest.raises(ValueError, match="gebreksomschrijving_omschrijving"):
        db_rak_to_excel.export_rak_to_excel(rak, tmp_path)
    assert not (tmp_path / "R1.xlsx").exists()
