from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from scripts.aggregate_processed_excels import aggregate_processed_excels
from scripts.nomic_csv_to_excel import (
    _get_all_rak_csv_dirs,
    _process_and_export_rak,
    _resolve_paths,
    export_rak_to_excel,
    main,
    process_rak,
)
from tekstherkenning_ark.cli import process_nomic_directory
from tekstherkenning_ark.enums import AansluitingStatus, MateriaalBovenbouw, NietBeschikbaar
from tekstherkenning_ark.models.boorweerstandsmeting import Boorweerstandsmeting
from tekstherkenning_ark.models.bovenbouw import Bovenbouw
from tekstherkenning_ark.models.gebrek import Gebrek, OnbekendGebrek, Scheur, ScheurHout, VloerBeschadigd
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving
from tekstherkenning_ark.models.nomic import Nomic, _unique_csv_name
from tekstherkenning_ark.models.nomic_record import NomicRecord
from tekstherkenning_ark.models.onderbouw import Onderbouw
from tekstherkenning_ark.models.paal import Paal
from tekstherkenning_ark.models.rak import Rak
from tekstherkenning_ark.models.rakdeel import Rakdeel
from tekstherkenning_ark.models.rakdeel_info import RakdeelInfo


def test_resolve_paths_from_rak_code_uses_nomic_directories(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Derive CSV and processed output folders from the configured Nomic root."""
    nomic_dir = tmp_path / "nomic"
    monkeypatch.setattr("scripts.nomic_csv_to_excel.constants.NOMIC_DIR", nomic_dir)

    csv_dir, output_dir = _resolve_paths("HEG0201", None, None)

    assert csv_dir == nomic_dir / "csv" / "HEG0201"
    assert output_dir == nomic_dir / "processed"


def test_resolve_paths_keeps_explicit_directories(tmp_path: Path) -> None:
    """Honor explicitly supplied CSV and output directories."""
    csv_dir = tmp_path / "csv"
    output_dir = tmp_path / "excel"

    assert _resolve_paths(None, csv_dir, output_dir) == (csv_dir, output_dir)


def test_resolve_paths_defaults_csv_directory_output_to_processed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Place explicit CSV-directory exports where the aggregation workflow reads them."""
    nomic_dir = tmp_path / "nomic"
    csv_dir = tmp_path / "nomic_run"
    monkeypatch.setattr("scripts.nomic_csv_to_excel.constants.NOMIC_DIR", nomic_dir)

    assert _resolve_paths(None, csv_dir, None) == (csv_dir, nomic_dir / "processed")


def _write_nomic_workflow_csvs(csv_dir: Path) -> None:
    """Write minimal semicolon-delimited workflow tables with mixed-case artifact names."""
    csv_dir.mkdir(parents=True)
    exports = {
        "Rakken": "raknaam;totale_lengte_m;opmerkingen\nTESTRak;12.5;Raknotitie\n",
        "Constructieomschrijvingen": "rakdeel_id;omschrijving\nConstructie A;Betonnen constructie.\n",
        "Palen": (
            "rakdeel_id;paal_nummer;diameter_haaks;diameter_parallel;diameter_gemiddeld;hoh_afstand_cm;"
            "hoh_paalnummer;schoor_graden;schoor_richting;afstand_frontwand_cm;is_scheefstand;is_paalbreuk;"
            "is_aantasting;aansluiting_status;positionering_aansluiting_cm;opmerkingen\n"
        ),
        "Kespen": (
            "rakdeel_id;kesp_nummer;hoogte_cm;breedte_cm;hoek_tov_lengte_as_graden;"
            "lengte_uitstekend_deel_cm;mate_inknijping_cm;indrukking_paal_in_kesp;"
            "is_opsluitklos_aanwezig;is_opsluitklos_aangetast;is_vervormd;is_aangetast;opmerkingen\n"
        ),
        "Gebrekomschrijvingen": "rakdeel_id;model_pad;codering;omschrijving;figuurnummer\n",
        "Toestandsbepalingen": "rakdeel_id;onderdeel;aangetast\n",
    }
    used_names: set[str] = set()
    for artifact_name, contents in exports.items():
        (csv_dir / _unique_csv_name(artifact_name, used_names)).write_text(contents, encoding="utf-8")


def test_nomic_workflow_csvs_run_through_excel_json_and_aggregate_scripts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Consume Nomic-style CSV artifacts with both import scripts and aggregate the workbook."""
    nomic_dir = tmp_path / "nomic"
    csv_dir = nomic_dir / "260101-1200-WF1-TESTRak"
    processed_dir = nomic_dir / "processed"
    _write_nomic_workflow_csvs(csv_dir)
    monkeypatch.setattr("scripts.nomic_csv_to_excel.constants.NOMIC_DIR", nomic_dir)
    monkeypatch.setattr("scripts.nomic_csv_to_excel.process_rak", lambda _rak: None)
    monkeypatch.setattr(Rak, "extract_rakdelen_info", lambda _self: None)
    monkeypatch.setattr(Rak, "classify_gebreken", lambda _self: None)
    monkeypatch.setattr(sys, "argv", ["nomic_csv_to_excel.py", "--csv-dir", str(csv_dir)])

    main()

    excel_path = processed_dir / "TESTRak.xlsx"
    assert excel_path.is_file()
    aggregate_path = aggregate_processed_excels(processed_dir)
    assert aggregate_path.is_file()

    json_path = process_nomic_directory(csv_dir, tmp_path / "json")
    assert json_path.is_file()
    assert json.loads(json_path.read_text(encoding="utf-8"))["raknaam"] == "TESTRak"


def test_process_and_export_rak_loads_csvs_through_nomic(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Use the Nomic run's CSV directory when assembling the Rak."""
    csv_dir = tmp_path / "csv"
    _write_nomic_workflow_csvs(csv_dir)
    nomic = Nomic.from_csvs(csv_dir)
    load_nomic = Mock(return_value=nomic)
    rak = Rak(rakdelen=[], raknaam="TESTRak", totale_lengte_m=12.5)
    load_rak = Mock(return_value=rak)
    process = Mock()
    export_path = tmp_path / "TESTRak.xlsx"
    export = Mock(return_value=export_path)
    monkeypatch.setattr(Nomic, "from_csvs", load_nomic)
    monkeypatch.setattr(Rak, "from_nomic_csvs", load_rak)
    monkeypatch.setattr("scripts.nomic_csv_to_excel.process_rak", process)
    monkeypatch.setattr("scripts.nomic_csv_to_excel.export_rak_to_excel", export)

    input_dir = tmp_path / "input"
    assert _process_and_export_rak(input_dir, tmp_path) == export_path

    load_nomic.assert_called_once_with(input_dir)
    load_rak.assert_called_once_with(nomic.output_folder)
    process.assert_called_once_with(rak)
    export.assert_called_once_with(rak, tmp_path)


def test_get_all_rak_csv_dirs_filters_by_name_and_sorts(tmp_path: Path) -> None:
    """Select immediate child folders with seven-character names and no underscores."""
    csv_root = tmp_path / "csv"
    csv_root.mkdir()
    (csv_root / "LYG0201").mkdir()
    (csv_root / "HEG0201").mkdir()
    (csv_root / "ABC_DEF").mkdir()
    (csv_root / "TOOLONG8").mkdir()
    (csv_root / "NESTED00").mkdir()
    (csv_root / "NESTED00" / "ABC1234").mkdir()
    (csv_root / "BAD0001").write_text("not a folder", encoding="utf-8")

    assert _get_all_rak_csv_dirs(csv_root) == [csv_root / "HEG0201", csv_root / "LYG0201"]


def test_main_all_processes_matching_folders_with_processed_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Process each matching folder in sorted order using the default processed folder."""
    nomic_dir = tmp_path / "nomic"
    csv_root = nomic_dir / "csv"
    (csv_root / "LYG0201").mkdir(parents=True)
    (csv_root / "HEG0201").mkdir()
    (csv_root / "ABC_DEF").mkdir()
    monkeypatch.setattr("scripts.nomic_csv_to_excel.constants.NOMIC_DIR", nomic_dir)

    calls: list[tuple[Path, Path | None]] = []
    monkeypatch.setattr(
        "scripts.nomic_csv_to_excel._process_and_export_rak",
        lambda csv_dir, output_dir: calls.append((csv_dir, output_dir)),
    )
    monkeypatch.setattr(sys, "argv", ["nomic_csv_to_excel.py", "--all"])

    main()

    assert calls == [
        (csv_root / "HEG0201", nomic_dir / "processed"),
        (csv_root / "LYG0201", nomic_dir / "processed"),
    ]


def test_export_rak_to_excel_writes_table_sheets(tmp_path: Path) -> None:
    """Write Rak table dataframes to a multi-sheet Excel workbook."""
    rak = Rak(
        rakdelen=[
            Rakdeel(
                rakdeel_id="Constructie A",
                bovenbouw=Bovenbouw(),
                onderbouw=Onderbouw(palen=[], kespen=[]),
            )
        ],
        raknaam="TESTRAK",
        totale_lengte_m=12.0,
        nomic_samenvattingen=[NomicRecord(tabel="rakken", toelichting="Summary row")],
        boorweerstandsmetingen=[
            Boorweerstandsmeting(
                rakdeel_id="Constructie A",
                codering="TESTRAK/Con.A/P1.1/BM",
                rak_code="TESTRAK",
                paal_nummer="P1.1",
                bma_nummer="18",
                diameter_paal_mm=240,
                hoogte_onder_nap_cm=108,
                hoogte_tov_onderzijde_fundering_cm=15,
                datum_meting="2025-01-15",
                resultaat_tekst="",
                pagina=28,
                bron="source",
                bron_rij="source row",
            )
        ],
    )
    rakdeel = rak.rakdelen[0]
    rakdeel.bovenbouw.materiaal = MateriaalBovenbouw.METSELWERK
    rakdeel.onderbouw.palen.append(
        Paal(
            paal_nummer="P1",
            diameter_haaks=NietBeschikbaar.LEEG,
            diameter_parallel=NietBeschikbaar.LEEG,
            diameter_gemiddeld=NietBeschikbaar.LEEG,
            hoh_afstand_cm=NietBeschikbaar.LEEG,
            hoh_paalnummer="",
            schoor_graden=NietBeschikbaar.LEEG,
            schoor_richting=NietBeschikbaar.LEEG,
            afstand_frontwand_cm=NietBeschikbaar.LEEG,
            is_scheefstand=NietBeschikbaar.LEEG,
            is_paalbreuk=NietBeschikbaar.LEEG,
            is_aantasting=NietBeschikbaar.LEEG,
            aansluiting_status=AansluitingStatus.GOED,
            positionering_aansluiting_cm=NietBeschikbaar.LEEG,
        )
    )

    excel_path = export_rak_to_excel(rak, tmp_path)

    assert excel_path.parent == tmp_path
    assert excel_path.name == "TESTRAK.xlsx"
    with pd.ExcelFile(excel_path) as workbook:
        assert {
            "rakken",
            "rakdelen",
            "bovenbouw",
            "onderbouw",
            "boorweerstandsmetingen",
            "samenvatting",
            "gebreken",
        }.issubset(workbook.sheet_names)
        exported_summary = pd.read_excel(workbook, sheet_name="samenvatting")
        exported_bovenbouw = pd.read_excel(workbook, sheet_name="bovenbouw")
        exported_palen = pd.read_excel(workbook, sheet_name="palen")
    assert exported_summary.loc[0, "toelichting"] == "Summary row"
    assert exported_bovenbouw.loc[0, "materiaal"] == "Metselwerk"
    assert pd.isna(exported_palen.loc[0, "diameter_haaks"])

    model_excel_path = rak.to_excel(tmp_path)
    with pd.ExcelFile(model_excel_path) as workbook:
        assert "Boorweerstandsmetingen" in workbook.sheet_names
        assert "Samenvatting" in workbook.sheet_names


def test_export_repeats_each_description_for_its_classified_defects(tmp_path: Path) -> None:
    """Export one source-description row per classified defect, retaining empty classifications."""
    rakdeel = Rakdeel(
        rakdeel_id="Constructie A",
        bovenbouw=Bovenbouw(
            gebreksomschrijvingen=[
                GebrekOmschrijving(
                    rakdeel_id="Constructie A",
                    model_pad="bovenbouw",
                    codering="GB1",
                    omschrijving="Een scheur en houtschade.",
                    figuurnummer="2",
                    extracted_gebreken=[Scheur(), ScheurHout()],
                ),
                GebrekOmschrijving(
                    rakdeel_id="Constructie A",
                    model_pad="bovenbouw",
                    codering="GB2",
                    omschrijving="Geen gebrek gevonden.",
                    figuurnummer="3",
                    extracted_gebreken=[],
                ),
                GebrekOmschrijving(
                    rakdeel_id="Constructie A",
                    model_pad="bovenbouw",
                    codering="GB3",
                    omschrijving="Een onbekend gebrek.",
                    figuurnummer="4",
                    extracted_gebreken=[
                        OnbekendGebrek(
                            voorstel_gebrek="Corrosie",
                            reden_onbekend="Geen van de bekende gebrektypen past bij de omschrijving.",
                        )
                    ],
                ),
            ]
        ),
    )
    rak = Rak(rakdelen=[rakdeel], raknaam="TESTRAK", totale_lengte_m=12.0)

    excel_path = export_rak_to_excel(rak, tmp_path)

    with pd.ExcelFile(excel_path) as workbook:
        exported_gebreken = pd.read_excel(workbook, sheet_name="gebreken")
        exported_scheuren = pd.read_excel(workbook, sheet_name="gebreken_Scheur")
        exported_houtschades = pd.read_excel(workbook, sheet_name="gebreken_ScheurHout")
        exported_onbekende_gebreken = pd.read_excel(workbook, sheet_name="gebreken_OnbekendGebrek")
        exported_rakdelen = pd.read_excel(workbook, sheet_name="rakdelen")
    assert exported_gebreken["codering"].tolist() == ["GB1", "GB1", "GB2", "GB3"]
    assert exported_gebreken["omschrijving"].tolist() == [
        "Een scheur en houtschade.",
        "Een scheur en houtschade.",
        "Geen gebrek gevonden.",
        "Een onbekend gebrek.",
    ]
    assert exported_gebreken["gebrek_type"].iloc[:2].tolist() == ["Scheur", "ScheurHout"]
    assert pd.isna(exported_gebreken["gebrek_type"].iloc[2])
    assert exported_scheuren["omschrijving"].tolist() == ["Een scheur en houtschade."]
    assert exported_houtschades["omschrijving"].tolist() == ["Een scheur en houtschade."]
    assert exported_onbekende_gebreken["omschrijving"].tolist() == ["Een onbekend gebrek."]
    assert exported_onbekende_gebreken["voorstel_gebrek"].tolist() == ["Corrosie"]
    assert exported_onbekende_gebreken["reden_onbekend"].tolist() == [
        "Geen van de bekende gebrektypen past bij de omschrijving."
    ]
    assert exported_rakdelen["rakdeel_id"].tolist() == ["Constructie A"]


def test_export_floor_damage_once_with_original_rakdeel_source(tmp_path: Path) -> None:
    """Keep mixed source defects at their original path in both Rak export formats."""
    rakdeel = Rakdeel(
        rakdeel_id="A",
        gebreksomschrijvingen=[
            GebrekOmschrijving(
                codering="GB1",
                omschrijving="Vloerschade en een scheur.",
                figuurnummer="",
                extracted_gebreken=[VloerBeschadigd(), Scheur()],
            )
        ],
    )
    rak = Rak(rakdelen=[rakdeel], raknaam="TESTRAK", totale_lengte_m=12.0)

    nomic_path = export_rak_to_excel(rak, tmp_path)
    with pd.ExcelFile(nomic_path) as workbook:
        rows = pd.read_excel(workbook, sheet_name="gebreken")
        floor_rows = pd.read_excel(workbook, sheet_name="gebreken_VloerBeschadigd")
    assert rows["gebrek_type"].tolist() == ["VloerBeschadigd", "Scheur"]
    assert floor_rows["codering"].tolist() == ["GB1"]
    assert floor_rows["model_pad"].tolist() == ["rakdeel"]
    model_path = rak.to_excel(tmp_path)
    floor_rows = pd.read_excel(model_path, sheet_name="Gebreken_VloerBeschadigd")
    assert len(floor_rows) == 1
    assert floor_rows.loc[0, "rakdeel_id"] == "TESTRAK/A"


def test_process_rak_enriches_missing_fields_and_classifies_generic_defects(monkeypatch: pytest.MonkeyPatch) -> None:
    """Enrich empty Nomic fields without overwriting CSV data and classify defect descriptions."""
    rakdeel = Rakdeel(
        rakdeel_id="Constructie A",
        omschrijving="Houten onderbouw uit 1990.",
        bouwjaar=1990,
        bovenbouw=Bovenbouw(),
        onderbouw=Onderbouw(palen=[], kespen=[]),
        gebreksomschrijvingen=[
            GebrekOmschrijving(
                rakdeel_id="Constructie A",
                model_pad="rakdeel",
                codering="GB1",
                omschrijving="Een scheur.",
                figuurnummer="2",
                citaat="Broncitaat",
            )
        ],
    )
    rak = Rak(rakdelen=[rakdeel], raknaam="TESTRAK", totale_lengte_m=12.0)

    def classify_defect(
        parent_model: type[Gebrek],
        system_prompt: str,
        user_prompt: str,
    ) -> list[Gebrek]:
        return [ScheurHout()]

    rakdeel_extraction = Mock(return_value=RakdeelInfo(bouwjaar=2000, lengte_rakdeel=10.5))
    monkeypatch.setattr("tekstherkenning_ark.models.rakdeel.extract_model_from_text", rakdeel_extraction)
    extraction = Mock(side_effect=classify_defect)
    monkeypatch.setattr("tekstherkenning_ark.models.rak.extract_list_of_models_from_text", extraction)

    process_rak(rak)

    assert rakdeel.bouwjaar == 1990
    assert rakdeel.lengte_m_omschrijving == 10.5
    assert isinstance(rakdeel.gebreken[0], ScheurHout)
    assert rakdeel.gebreksomschrijvingen[0].codering == "GB1"
    assert rakdeel.gebreksomschrijvingen[0].figuurnummer == "2"
    assert rakdeel.gebreksomschrijvingen[0].citaat == "Broncitaat"
    assert rakdeel.gebreksomschrijvingen[0].omschrijving == "Een scheur."
    assert rakdeel.onderbouw.materiaal is NietBeschikbaar.LEEG

    process_rak(rak)
    extraction.assert_called_once()
    assert rakdeel_extraction.call_count == 2

    rak.clear_classified_gebreken()
    process_rak(rak)
    assert rakdeel_extraction.call_count == 3
    assert len(rakdeel.gebreken) == 1
    assert rakdeel.gebreksomschrijvingen[0].codering == "GB1"
