from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
import pytest

from scripts.nomic_csv_to_excel import (
    _get_all_rak_csv_dirs,
    _get_gebreken_rows,
    _resolve_paths,
    export_rak_to_excel,
    main,
    process_rak,
)
from tekstherkenning_ark.enums import AansluitingStatus, MateriaalBovenbouw, NietBeschikbaar
from tekstherkenning_ark.models.boorweerstandsmeting import Boorweerstandsmeting
from tekstherkenning_ark.models.bovenbouw import Bovenbouw
from tekstherkenning_ark.models.gebrek import (
    Gebrek,
    OnbekendGebrek,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
    VloerBeschadigd,
)
from tekstherkenning_ark.models.gebrek_omschrijving import GebrekOmschrijving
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
        ],
    )
    rakdeel.assign_overige_gebreken_to_children(rakdeel.gebreksomschrijvingen)
    rak = Rak(rakdelen=[rakdeel], raknaam="TESTRAK", totale_lengte_m=12.0)

    excel_path = export_rak_to_excel(rak, tmp_path)

    with pd.ExcelFile(excel_path) as workbook:
        exported_gebreken = pd.read_excel(workbook, sheet_name="gebreken")
        exported_scheuren = pd.read_excel(workbook, sheet_name="gebreken_Scheur")
        exported_houtschades = pd.read_excel(workbook, sheet_name="gebreken_ScheurHout")
        exported_onbekende_gebreken = pd.read_excel(workbook, sheet_name="gebreken_OnbekendGebrek")
        exported_rakdelen = pd.read_excel(workbook, sheet_name="rakdelen")
    exported_gebreken = exported_gebreken.sort_values(["codering", "gebrek_type"]).reset_index(drop=True)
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
    """Export linked defects once at their assigned paths, including their common source."""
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
    rakdeel.assign_overige_gebreken_to_children(rakdeel.gebreksomschrijvingen)

    nomic_path = export_rak_to_excel(rak, tmp_path)
    with pd.ExcelFile(nomic_path) as workbook:
        rows = pd.read_excel(workbook, sheet_name="gebreken")
        floor_rows = pd.read_excel(workbook, sheet_name="gebreken_VloerBeschadigd")
    assert set(rows["gebrek_type"]) == {"VloerBeschadigd", "Scheur"}
    assert floor_rows["codering"].tolist() == ["GB1"]
    assert floor_rows["model_pad"].tolist() == ["onderbouw"]
    model_path = rak.to_excel(tmp_path)
    floor_rows = pd.read_excel(model_path, sheet_name="Gebreken_VloerBeschadigd")
    assert len(floor_rows) == 1
    assert floor_rows.loc[0, "rakdeel_id"] == "A"
    assert floor_rows.loc[0, "omschrijving"] == "Vloerschade en een scheur."
    assert not {"gebrek", "gekoppelde_gebreken", "extracted_gebreken"} & set(floor_rows.columns)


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
    assert isinstance(rakdeel.onderbouw.gebreken[0], ScheurHout)
    assert rakdeel.onderbouw.gekoppelde_gebreken[0].omschrijving is rakdeel.gebreksomschrijvingen[0]
    assert rakdeel.gebreksomschrijvingen[0].codering == "GB1"
    assert rakdeel.gebreksomschrijvingen[0].figuurnummer == "2"
    assert rakdeel.gebreksomschrijvingen[0].citaat == "Broncitaat"
    assert rakdeel.gebreksomschrijvingen[0].omschrijving == "Een scheur."
    assert rakdeel.onderbouw.materiaal is NietBeschikbaar.LEEG

    with pytest.raises(ValueError, match="already.*classified"):
        process_rak(rak)
    extraction.assert_called_once()
    assert rakdeel_extraction.call_count == 2

    rak.clear_classified_gebreken()
    process_rak(rak)
    assert rakdeel_extraction.call_count == 3
    assert len(rakdeel.onderbouw.gebreken) == 1
    assert rakdeel.onderbouw.gekoppelde_gebreken[0].omschrijving.codering == "GB1"


def test_export_rows_use_routed_owners_for_split_descriptions(monkeypatch: pytest.MonkeyPatch) -> None:
    """Export the destination path for each defect rather than the original source path."""
    source = GebrekOmschrijving(codering="GB1", omschrijving="Scheuren.", figuurnummer="", model_pad="rakdeel")
    rakdeel = Rakdeel(rakdeel_id="A", gebreksomschrijvingen=[source])
    rak = Rak(rakdelen=[rakdeel], raknaam="TESTRAK", totale_lengte_m=12.0)
    monkeypatch.setattr(
        "tekstherkenning_ark.models.rak.extract_list_of_models_from_text",
        lambda *_args: [ScheurHout(), ScheurMetselwerk()],
    )

    rak.classify_gebreken()
    rows = _get_gebreken_rows(rak)

    assert {(row["gebrek_type"], row["model_pad"]) for row in rows} == {
        ("ScheurHout", "onderbouw"),
        ("ScheurMetselwerk", "bovenbouw"),
    }
