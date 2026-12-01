"""Tests for Nomic loading, Rak exports, and serialization."""

import csv
import json
from pathlib import Path

import pandas as pd
import pytest
from polyfactory.factories.pydantic_factory import ModelFactory
from pydantic import BaseModel

from tekstherkenning_ark.enums import MateriaalBovenbouw, MateriaalOnderbouw, NietBeschikbaar
from tekstherkenning_ark.models.boorweerstandsmeting import Boorweerstandsmeting
from tekstherkenning_ark.models.gebrek import GEBREK_MODEL_TYPES, Gebrek, GebrekModel, Scheur
from tekstherkenning_ark.models.houtmonster import Houtmonster
from tekstherkenning_ark.models.rak import Rak


def _write_nomic_csv(path: Path, columns: tuple[str, ...], rows: list[dict[str, str]]) -> None:
    """Write a small Nomic CSV fixture."""
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _without_defect_type_tags(value):
    """Normalize serialized defects for comparison with legacy untagged fixtures."""
    if isinstance(value, dict):
        return {
            key: _without_defect_type_tags(item)
            for key, item in value.items()
            if not (key == "type" and "gebrek_type" in value)
        }
    if isinstance(value, list):
        return [_without_defect_type_tags(item) for item in value]
    return value


def _create_boorweerstandsmetingen_csv_fixture(csv_dir: Path) -> None:
    """Create one boorweerstandsmeting row with an unmodeled source column."""
    _write_nomic_csv(
        csv_dir / "boorweerstandsmetingen.csv",
        (
            "rakdeel_id",
            "codering",
            "rak_code",
            "paal_nummer",
            "bma_nummer",
            "diameter_paal_mm",
            "hoogte_onder_nap_cm",
            "hoogte_tov_onderzijde_fundering_cm",
            "datum_meting",
            "resultaat_tekst",
            "pagina",
            "bron",
            "bron_rij",
            "extractie_id",
        ),
        [
            {
                "rakdeel_id": "Constructie A",
                "codering": "TESTRAK/Con.A/P1.1/BM",
                "rak_code": "TESTRAK",
                "paal_nummer": "P1.1",
                "bma_nummer": "28en 29",
                "diameter_paal_mm": "240",
                "hoogte_onder_nap_cm": "108",
                "hoogte_tov_onderzijde_fundering_cm": "15",
                "datum_meting": "2025-01-15",
                "resultaat_tekst": "Door grond loopt de weerstand niet terug",
                "pagina": "28",
                "bron": "[BMA 18](report?page=28)",
                "bron_rij": "TESTRAK/Con.A/P1.1/BM | 240 | 18",
                "extractie_id": "BM-001",
            }
        ],
    )


def _create_nomic_csv_fixture(
    csv_dir: Path,
    include_houtmonsters: bool = False,
) -> None:
    """Create the required CSV tables for one rak and one rakdeel."""
    _write_nomic_csv(
        csv_dir / "rakken.csv",
        ("raknaam", "totale_lengte_m", "opmerkingen", "aantal_rakdelen", "bron", "pagina"),
        [
            {
                "raknaam": "TESTRAK",
                "totale_lengte_m": "12.5",
                "opmerkingen": "Raknotitie",
                "aantal_rakdelen": "1",
                "bron": "rakkenbron",
                "pagina": "2",
            }
        ],
    )
    _write_nomic_csv(
        csv_dir / "constructieomschrijvingen.csv",
        (
            "rak_id",
            "rakdeel_id",
            "omschrijving",
            "lengte_m_omschrijving",
            "bouwjaar",
            "opmerkingen",
            "toelichting",
            "conflicten",
            "bron",
            "pagina",
        ),
        [
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "omschrijving": "Betonnen constructie.",
                "lengte_m_omschrijving": "12.5",
                "bouwjaar": "1998",
                "opmerkingen": "Rakdeelnotitie",
                "toelichting": "Nomic toelichting",
                "conflicten": "Geen",
                "bron": "rakdelenbron",
                "pagina": "3",
            }
        ],
    )
    _write_nomic_csv(
        csv_dir / "palen.csv",
        (
            "rak_id",
            "rakdeel_id",
            "paal_nummer",
            "diameter_haaks",
            "diameter_parallel",
            "diameter_gemiddeld",
            "hoh_afstand_cm",
            "hoh_paalnummer",
            "schoor_graden",
            "schoor_richting",
            "afstand_frontwand_cm",
            "is_scheefstand",
            "is_paalbreuk",
            "is_aantasting",
            "aansluiting_status",
            "positionering_aansluiting_cm",
            "opmerkingen",
            "bron",
            "pagina",
            "bron_rij",
        ),
        [
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "paal_nummer": "P1.1",
                "diameter_haaks": "200",
                "diameter_parallel": "210",
                "diameter_gemiddeld": "205",
                "hoh_afstand_cm": "50",
                "hoh_paalnummer": "P1.2",
                "schoor_graden": "0",
                "schoor_richting": "LR",
                "afstand_frontwand_cm": "10",
                "is_scheefstand": "False",
                "is_paalbreuk": "False",
                "is_aantasting": "False",
                "aansluiting_status": "G",
                "positionering_aansluiting_cm": "0",
                "opmerkingen": "Paalnotitie",
                "bron": "palenbron",
                "pagina": "6",
                "bron_rij": "P1.1 | 200 | 210",
            }
        ],
    )
    _write_nomic_csv(
        csv_dir / "kespen.csv",
        (
            "rak_id",
            "rakdeel_id",
            "kesp_nummer",
            "hoogte_cm",
            "breedte_cm",
            "hoek_tov_lengte_as_graden",
            "lengte_uitstekend_deel_cm",
            "mate_inknijping_cm",
            "indrukking_paal_in_kesp",
            "is_opsluitklos_aanwezig",
            "is_opsluitklos_aangetast",
            "is_vervormd",
            "is_aangetast",
            "opmerkingen",
            "bron",
            "pagina",
            "bron_rij",
        ),
        [
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "kesp_nummer": "K1",
                "hoogte_cm": "20",
                "breedte_cm": "25",
                "hoek_tov_lengte_as_graden": "0",
                "lengte_uitstekend_deel_cm": "30",
                "mate_inknijping_cm": "0",
                "indrukking_paal_in_kesp": "False",
                "is_opsluitklos_aanwezig": "True",
                "is_opsluitklos_aangetast": "False",
                "is_vervormd": "False",
                "is_aangetast": "False",
                "opmerkingen": "Kespnotitie",
                "bron": "kespenbron",
                "pagina": "7",
                "bron_rij": "K1 | 20 | 25",
            }
        ],
    )
    _write_nomic_csv(
        csv_dir / "gebrekomschrijvingen.csv",
        (
            "rak_id",
            "rakdeel_id",
            "model_pad",
            "codering",
            "omschrijving",
            "figuurnummer",
            "gebrek_sleutel",
            "gebrek_type",
            "citaat",
            "afstand_van_startrak_m",
            "bron",
            "pagina",
        ),
        [
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "model_pad": "bovenbouw",
                "codering": "GB1",
                "omschrijving": "Een generiek gebrek.",
                "figuurnummer": "",
                "gebrek_sleutel": "GB1",
                "gebrek_type": "ScheurMetselwerk",
                "citaat": "Een broncitaat.",
                "afstand_van_startrak_m": "3.2",
                "bron": "gebrekenbron",
                "pagina": "8",
            },
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "model_pad": "onderbouw/palen",
                "codering": "TESTRAK/P1.1/GB",
                "omschrijving": "Een generiek paalgebrek.",
                "figuurnummer": "",
                "gebrek_sleutel": "GB2",
                "gebrek_type": "Aantasting",
                "citaat": "Een paalcitaat.",
                "afstand_van_startrak_m": "",
                "bron": "gebrekenbron",
                "pagina": "9",
            },
        ],
    )
    _write_nomic_csv(
        csv_dir / "toestandsbepalingen.csv",
        ("rak_id", "rakdeel_id", "model_pad", "onderdeel", "aangetast", "bron", "pagina", "bron_rij"),
        [
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "model_pad": "bovenbouw",
                "onderdeel": "metselwerk",
                "aangetast": "Ja",
                "bron": "toestandbron",
                "pagina": "10",
                "bron_rij": "bovenbouw | Ja",
            },
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "model_pad": "onderbouw/vloer",
                "onderdeel": "vloer",
                "aangetast": "Nee",
                "bron": "toestandbron",
                "pagina": "11",
                "bron_rij": "vloer | Nee",
            },
        ],
    )
    if include_houtmonsters:
        _write_nomic_csv(
            csv_dir / "houtmonsters.csv",
            (
                "rak_id",
                "rakdeel_id",
                "codering",
                "rak_code",
                "paal_nummer",
                "houtmonster_code",
                "diameter_paal_ter_hoogte_houtmonster_mm",
                "hoogte_onder_nap_cm",
                "hoogte_tov_onderzijde_fundering_cm",
                "is_wankant_aanwezig",
                "datum_monstername",
                "is_aangetast",
                "stichtingjaar",
                "opmerkingen",
                "bron",
                "pagina",
                "bron_rij",
            ),
            [
                {
                    "rak_id": "TESTRAK",
                    "rakdeel_id": "Constructie A",
                    "codering": "TESTRAK/P1.1/HM",
                    "rak_code": "TESTRAK",
                    "paal_nummer": "P1.1",
                    "houtmonster_code": "HM00001",
                    "diameter_paal_ter_hoogte_houtmonster_mm": "205",
                    "hoogte_onder_nap_cm": "140",
                    "hoogte_tov_onderzijde_fundering_cm": "20",
                    "is_wankant_aanwezig": "True",
                    "datum_monstername": "30-03-2022",
                    "is_aangetast": "False",
                    "stichtingjaar": "1900",
                    "opmerkingen": "Monster notitie",
                    "bron": "houtmonstersbron",
                    "pagina": "12",
                    "bron_rij": "HM00001 | P1.1",
                }
            ],
        )


def test_from_nomic_csvs_builds_rak_hierarchy_and_source_descriptions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Load source descriptions without invoking classification."""
    _create_nomic_csv_fixture(tmp_path, include_houtmonsters=True)
    _create_boorweerstandsmetingen_csv_fixture(tmp_path)
    monkeypatch.setattr(
        Gebrek,
        "classify_gebrek",
        lambda *_args: pytest.fail("Nomic loading must not invoke the classifier"),
    )

    rak = Rak.from_nomic_csvs(tmp_path)
    rakdeel = rak.rakdelen[0]

    assert rak.raknaam == "TESTRAK"
    assert rak.totale_lengte_m == 12.5
    assert rak.opmerkingen == "Raknotitie"
    assert rak.nomic_aantal_rakdelen == 1
    assert rak.bron == "rakkenbron"
    assert rak.pagina == 2
    assert rakdeel.rakdeel_id == "Constructie A"
    assert rakdeel.rak_id == "TESTRAK"
    assert rakdeel.toelichting == "Nomic toelichting"
    assert rakdeel.conflicten == "Geen"
    assert rakdeel.bron == "rakdelenbron"
    assert rakdeel.onderbouw.palen[0].paal_nummer == "P1.1"
    assert rakdeel.onderbouw.palen[0].bron_rij == "P1.1 | 200 | 210"
    paal_gebrek = rakdeel.onderbouw.palen[0].gebreksomschrijvingen[0]
    assert paal_gebrek.codering == "TESTRAK/P1.1/GB"
    assert paal_gebrek.gebrek_type == "Aantasting"
    assert paal_gebrek.citaat == "Een paalcitaat."
    assert rakdeel.onderbouw.kespen[0].kesp_nummer == "K1"
    assert rakdeel.bovenbouw.gebreksomschrijvingen[0].gebrek_type == "ScheurMetselwerk"
    assert not rak.alle_gebreken
    assert rakdeel.bovenbouw.materiaal is NietBeschikbaar.LEEG
    assert rakdeel.bovenbouw.bovenkant_deksteen_cm_tov_nap is None
    assert rakdeel.onderbouw.materiaal is NietBeschikbaar.LEEG
    assert rakdeel.bovenbouw.toestand_onderdelen[0].aangetast is True
    assert rakdeel.bovenbouw.toestand_onderdelen[0].bron == "toestandbron"
    assert rakdeel.onderbouw.palen[0].houtmonsters[0].bron == "houtmonstersbron"
    assert rak.boorweerstandsmetingen[0].extractie_id == "BM-001"
    assert rakdeel.onderbouw.vloer is not None
    assert rakdeel.onderbouw.vloer.materiaal == NietBeschikbaar.LEEG
    assert rakdeel.onderbouw.vloer.bovenkant_vloer_cm_tov_nap is None
    assert rakdeel.onderbouw.vloer.is_meerdere_locaties is None
    assert rakdeel.onderbouw.onderloopsheidscherm is None
    assert rak.unassigned_houtmonsters == []

    restored = Rak.model_validate_json(rak.model_dump_json())
    assert restored.rakdelen[0].bovenbouw.gebreksomschrijvingen[0].citaat == "Een broncitaat."
    assert restored.rakdelen[0].onderbouw.palen[0].gebreksomschrijvingen[0].codering == "TESTRAK/P1.1/GB"
    toestanden_df = rak._get_toestandsbepalingen_df()
    assert toestanden_df.loc[0, "bron"] == "toestandbron"

    excel_path = rak.to_excel(tmp_path)
    with pd.ExcelFile(excel_path) as workbook:
        exported_rak = pd.read_excel(workbook, sheet_name="Rak")
        exported_rakdelen = pd.read_excel(workbook, sheet_name="Rakdelen")
        exported_bovenbouw = pd.read_excel(workbook, sheet_name="Bovenbouw")
        exported_onderbouw = pd.read_excel(workbook, sheet_name="Onderbouw")
        exported_palen = pd.read_excel(workbook, sheet_name="Palen")
        exported_kespen = pd.read_excel(workbook, sheet_name="Kespen")
        assert "Gebreken_Gebrek" not in workbook.sheet_names
        exported_conditions = pd.read_excel(workbook, sheet_name="Onderdeel_Aantasting")
        exported_houtmonsters = pd.read_excel(workbook, sheet_name="Houtmonsters")
        exported_boorweerstandsmetingen = pd.read_excel(workbook, sheet_name="Boorweerstandsmetingen")
    assert exported_rak.loc[0, "bron"] == "rakkenbron"
    assert exported_rakdelen.loc[0, "toelichting"] == "Nomic toelichting"
    assert "materiaal" in exported_bovenbouw.columns
    assert "materiaal" in exported_onderbouw.columns
    assert exported_palen.loc[0, "bron_rij"] == "P1.1 | 200 | 210"
    assert exported_kespen.loc[0, "bron_rij"] == "K1 | 20 | 25"
    assert exported_conditions["bron"].tolist() == ["toestandbron", "toestandbron"]
    assert exported_houtmonsters.loc[0, "bron"] == "houtmonstersbron"
    assert exported_boorweerstandsmetingen.loc[0, "extractie_id"] == "BM-001"


def test_from_nomic_csvs_keeps_unmatched_descriptions(tmp_path: Path) -> None:
    """Keep unknown rakdelen, components and paths on their nearest known owner."""
    _create_nomic_csv_fixture(tmp_path)
    csv_path = tmp_path / "gebrekomschrijvingen.csv"
    frame = pd.read_csv(csv_path, keep_default_na=False)
    additions = [
        {"rakdeel_id": "Onbekend", "model_pad": "bovenbouw", "codering": "X", "omschrijving": "Onbekend rakdeel"},
        {
            "rakdeel_id": "Constructie A",
            "model_pad": "onderbouw/palen",
            "codering": "TESTRAK/P9.9/GB",
            "omschrijving": "Onbekende paal",
        },
        {
            "rakdeel_id": "Constructie A",
            "model_pad": "ander/onderdeel",
            "codering": "Y",
            "omschrijving": "Onbekend pad",
        },
    ]
    pd.concat([frame, pd.DataFrame(additions)], ignore_index=True).fillna("").to_csv(csv_path, index=False)

    rak = Rak.from_nomic_csvs(tmp_path)

    assert [source.omschrijving for source in rak.gebreksomschrijvingen] == ["Onbekend rakdeel"]
    assert [source.omschrijving for source in rak.rakdelen[0].gebreksomschrijvingen] == [
        "Onbekende paal",
        "Onbekend pad",
    ]


def test_from_nomic_csvs_preserves_textual_source_values(tmp_path: Path) -> None:
    """Preserve numeric-looking text in every description source column."""
    _create_nomic_csv_fixture(tmp_path)
    row = {
        "rak_id": "0001",
        "rakdeel_id": "Constructie A",
        "model_pad": "bovenbouw",
        "codering": "0002",
        "omschrijving": "0003",
        "figuurnummer": "0004",
        "bron_rij": "0005",
        "bron": "0006",
        "pagina": "0007",
        "extractie_id": "0008",
    }
    _write_nomic_csv(tmp_path / "gebrekomschrijvingen.csv", tuple(row), [row])

    rak = Rak.from_nomic_csvs(tmp_path)
    restored = Rak.model_validate_json(rak.model_dump_json())

    assert restored.rakdelen[0].bovenbouw.gebreksomschrijvingen[0].model_dump() == row


def test_from_nomic_csvs_routes_descriptions_to_existing_and_unmatched_nodes(tmp_path: Path) -> None:
    """Route every source once, including descriptions with unknown targets."""
    _create_nomic_csv_fixture(tmp_path)
    columns = ("rak_id", "rakdeel_id", "model_pad", "codering", "omschrijving", "figuurnummer")
    targets = [
        ("", "rak", "R"),
        ("Constructie A", "rakdeel", "RD"),
        ("Constructie A", "bovenbouw", "B"),
        ("Constructie A", "onderbouw", "O"),
        ("Constructie A", "onderbouw/vloer", "V"),
        ("Constructie A", "onderbouw/palen", "TESTRAK/P1.1/GB"),
        ("Constructie A", "onderbouw/kespen", "TESTRAK/K1/GB"),
        ("Onbekend", "bovenbouw", "UNKNOWN-RAKDEEL"),
        ("Constructie A", "onderbouw/palen", "TESTRAK/P9.9/GB"),
        ("Constructie A", "onderbouw/kespen", "TESTRAK/K9/GB"),
        ("Constructie A", "onderbouw/onderloopsheidscherm", "UNKNOWN-SCHERM"),
        ("Constructie A", "onbekend", "UNKNOWN-PATH"),
    ]
    rows = [
        {
            "rak_id": "TESTRAK",
            "rakdeel_id": rakdeel_id,
            "model_pad": model_pad,
            "codering": codering,
            "omschrijving": codering,
            "figuurnummer": "",
        }
        for rakdeel_id, model_pad, codering in targets
    ]
    _write_nomic_csv(tmp_path / "gebrekomschrijvingen.csv", columns, rows)

    rak = Rak.from_nomic_csvs(tmp_path)
    rakdeel = rak.rakdelen[0]
    assert [row.codering for row in rak.gebreksomschrijvingen] == ["R", "UNKNOWN-RAKDEEL"]
    assert [row.codering for row in rakdeel.gebreksomschrijvingen] == [
        "RD",
        "TESTRAK/P9.9/GB",
        "TESTRAK/K9/GB",
        "UNKNOWN-SCHERM",
        "UNKNOWN-PATH",
    ]
    assert [row.codering for row in rakdeel.bovenbouw.gebreksomschrijvingen] == ["B"]
    assert [row.codering for row in rakdeel.onderbouw.gebreksomschrijvingen] == ["O"]
    assert [row.codering for row in rakdeel.onderbouw.vloer.gebreksomschrijvingen] == ["V"]
    assert [row.codering for row in rakdeel.onderbouw.palen[0].gebreksomschrijvingen] == ["TESTRAK/P1.1/GB"]
    assert [row.codering for row in rakdeel.onderbouw.kespen[0].gebreksomschrijvingen] == ["TESTRAK/K1/GB"]


def test_nomic_cli_loads_and_classifies_before_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Export classified Nomic rows without making external LLM requests."""
    from tekstherkenning_ark.cli import process_nomic_directory

    csv_dir = tmp_path / "csv"
    csv_dir.mkdir()
    _create_nomic_csv_fixture(csv_dir)

    async def classify(defect: Gebrek) -> list[GebrekModel]:
        return [Scheur(**defect._values_for_classification())]

    monkeypatch.setattr(Gebrek, "classify_gebrek", classify)
    output_path = process_nomic_directory(csv_dir, tmp_path / "exports")
    restored = Rak.model_validate_json(output_path.read_text(encoding="utf-8"))

    assert output_path.name.startswith("TESTRAK_")
    assert len(restored.alle_gebreken) == 2
    assert restored.rakdelen[0].bovenbouw.gebreken[0].codering == "GB1"
    assert restored.rakdelen[0].bovenbouw.gebreksomschrijvingen[0].citaat == "Een broncitaat."


def test_nomic_cli_does_not_export_on_classification_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A classification failure must not create an apparently successful JSON export."""
    from tekstherkenning_ark.cli import process_nomic_directory

    csv_dir = tmp_path / "csv"
    csv_dir.mkdir()
    _create_nomic_csv_fixture(csv_dir)

    async def fail_classification(defect: Gebrek) -> list[GebrekModel]:
        raise RuntimeError("Classification failed")

    monkeypatch.setattr(Gebrek, "classify_gebrek", fail_classification)
    with pytest.raises(RuntimeError, match="Classification failed"):
        process_nomic_directory(csv_dir, tmp_path / "exports")
    assert not (tmp_path / "exports").exists()


def test_to_excel_exports_enum_values(tmp_path: Path) -> None:
    """Write enum values rather than enum member names to Excel."""
    _create_nomic_csv_fixture(tmp_path)
    rak = Rak.from_nomic_csvs(tmp_path)
    rak.rakdelen[0].bovenbouw.materiaal = MateriaalBovenbouw.METSELWERK
    rak.rakdelen[0].onderbouw.materiaal = MateriaalOnderbouw.HOUT

    excel_path = rak.to_excel(tmp_path)

    with pd.ExcelFile(excel_path) as workbook:
        bovenbouw = pd.read_excel(workbook, sheet_name="Bovenbouw")
        onderbouw = pd.read_excel(workbook, sheet_name="Onderbouw")

    assert bovenbouw.loc[0, "materiaal"] == "Metselwerk"
    assert onderbouw.loc[0, "materiaal"] == "Hout"


def test_from_nomic_csvs_loads_optional_boorweerstandsmetingen(tmp_path: Path):
    """Load boorweerstandsmetingen when their optional Nomic CSV is present."""
    _create_nomic_csv_fixture(tmp_path)
    _create_boorweerstandsmetingen_csv_fixture(tmp_path)

    rak = Rak.from_nomic_csvs(tmp_path)

    assert len(rak.boorweerstandsmetingen) == 1
    meting = rak.boorweerstandsmetingen[0]
    assert isinstance(meting, Boorweerstandsmeting)
    assert meting.rakdeel_id == "Constructie A"
    assert meting.bma_nummer == "28en 29"
    assert meting.diameter_paal_mm == 240
    assert meting.resultaat_tekst == "Door grond loopt de weerstand niet terug"
    assert meting.extractie_id == "BM-001"


def test_from_nomic_csvs_loads_and_exports_auxiliary_tables(tmp_path: Path):
    """Preserve the complete rows from auxiliary Nomic CSVs."""
    _create_nomic_csv_fixture(tmp_path)
    _write_nomic_csv(
        tmp_path / "document.csv",
        ("document_id", "rapportnaam", "bron"),
        [{"document_id": "doc-1", "rapportnaam": "Inspectie", "bron": "documentbron"}],
    )
    _write_nomic_csv(
        tmp_path / "samenvatting.csv",
        (
            "tabel",
            "rakdeel_id",
            "rijen_gevonden",
            "rijen_verwacht",
            "bron_verwacht",
            "aantal_wijzigingen",
            "ontbrekende_items",
            "status",
            "toelichting",
        ),
        [
            {
                "tabel": "document",
                "rakdeel_id": "",
                "rijen_gevonden": "1",
                "rijen_verwacht": "1",
                "bron_verwacht": "",
                "aantal_wijzigingen": "0",
                "ontbrekende_items": "",
                "status": "ok",
                "toelichting": "1 document-rij.",
            }
        ],
    )
    _write_nomic_csv(
        tmp_path / "wijzigingen.csv",
        ("wijziging_id", "kolom", "oude_waarde", "nieuwe_waarde"),
        [{"wijziging_id": "wijz-1", "kolom": "status", "oude_waarde": "fout", "nieuwe_waarde": "ok"}],
    )

    rak = Rak.from_nomic_csvs(tmp_path)

    assert rak.nomic_document[0].rapportnaam == "Inspectie"
    assert rak.nomic_samenvattingen[0].toelichting == "1 document-rij."
    assert rak.nomic_wijzigingen[0].nieuwe_waarde == "ok"

    excel_path = rak.to_excel(tmp_path)
    with pd.ExcelFile(excel_path) as workbook:
        exported_document = pd.read_excel(workbook, sheet_name="Document")
        exported_summary = pd.read_excel(workbook, sheet_name="Samenvatting")
        exported_changes = pd.read_excel(workbook, sheet_name="Wijzigingen")
    assert exported_document.loc[0, "rapportnaam"] == "Inspectie"
    assert exported_summary.loc[0, "toelichting"] == "1 document-rij."
    assert exported_changes.loc[0, "nieuwe_waarde"] == "ok"


def test_from_nomic_csvs_assigns_houtmonsters_to_paal(tmp_path: Path):
    """Load HEG-style wood-sample columns and attach each sample to its pile."""
    _create_nomic_csv_fixture(tmp_path, include_houtmonsters=True)

    rak = Rak.from_nomic_csvs(tmp_path)
    houtmonster = rak.rakdelen[0].onderbouw.palen[0].houtmonsters[0]

    assert isinstance(houtmonster, Houtmonster)
    assert houtmonster.houtmonster_code == "HM00001"
    assert houtmonster.diameter_paal_ter_hoogte_houtmonster_mm == 205
    assert houtmonster.stichtingjaar == 1900
    assert rak.unassigned_houtmonsters == []


def test_from_nomic_csvs_creates_empty_structures_without_csvs(tmp_path: Path):
    """Create empty upper/lower structures without requiring their CSV files."""
    _create_nomic_csv_fixture(tmp_path)

    rak = Rak.from_nomic_csvs(tmp_path)

    assert rak.rakdelen[0].bovenbouw.materiaal is NietBeschikbaar.LEEG
    assert rak.rakdelen[0].onderbouw.materiaal is NietBeschikbaar.LEEG
    assert len(rak.rakdelen[0].onderbouw.palen) == 1
    assert len(rak.rakdelen[0].onderbouw.kespen) == 1


def test_from_nomic_csvs_requires_non_optional_csv_files(tmp_path: Path):
    """Raise an explicit error when a required Nomic CSV is missing."""
    _create_nomic_csv_fixture(tmp_path)
    (tmp_path / "kespen.csv").unlink()

    with pytest.raises(FileNotFoundError, match="kespen.csv"):
        Rak.from_nomic_csvs(tmp_path)






    # header gebrekcodering constructie B tabel meegneomen als onbekend gebrek






    # expected = 1549 + 1"NM" (total len 97, numerical len 96)


class TestRakToJson:
    def test_mock_rak_scheuren_to_json(self, mock_rak_with_scheuren: Rak, mock_rak_with_scheuren_json: str):
        """Test that a mock Rak with scheuren can be serialized to JSON."""
        json_str = mock_rak_with_scheuren.model_dump_json(indent=2)

        # Uncomment these line to update the expected JSON file with the current output
        # (useful when intentionally changing the model structure or test data)

        # from tests.conftest import TEST_DATA_DIR
        # (TEST_DATA_DIR / "mock_rak_with_scheuren.json").write_text(json_str, encoding="utf-8")

        expected_dict = json.loads(mock_rak_with_scheuren_json)
        actual_dict = json.loads(json_str)

        assert _without_defect_type_tags(actual_dict["rakdelen"][0]["bovenbouw"]["gebreken"]) == _without_defect_type_tags(
            expected_dict["rakdelen"][0]["bovenbouw"]["gebreken"]
        ), "Gebreken in bovenbouw komen niet overeen"

        assert _without_defect_type_tags(actual_dict["rakdelen"][0]["alle_gebreken"]) == _without_defect_type_tags(
            expected_dict["rakdelen"][0]["alle_gebreken"]
        )

    @pytest.mark.parametrize("gebrek_class", GEBREK_MODEL_TYPES)
    def test_defect_models_to_json(self, gebrek_class: type[BaseModel]):
        """Test every standalone defect model can be serialized in a Rak."""

        # Create a mock instance of the subclass using a ModelFactory,
        # which will fill in all required fields with dummy data
        class SubclassMockFactory(ModelFactory[gebrek_class]):
            __model__ = gebrek_class

        instance = SubclassMockFactory.build()

        # Check if we actually got an instance of the correct class
        assert isinstance(instance, gebrek_class), f"Factory did not create an instance of {gebrek_class.__name__}"

        # Put the gebrek in a Rak
        rak = Rak(
            raknaam="TESTRAK",
            totale_lengte_m=10.0,
            rakdelen=[],
            gebreken=[instance],
        )

        # Create the JSON string from the instance
        json_str = rak.model_dump_json(indent=2)

        assert json_str is not None, f"JSON serialization failed for {gebrek_class.__name__}"

        # Retrieve all expected fields for the subclass
        expected_fields = list(gebrek_class.model_fields.keys()) + list(gebrek_class.model_computed_fields.keys())

        # Typed defect models include their own fields rather than inheriting them.
        if gebrek_class != Gebrek:
            assert len(expected_fields) > len(Gebrek.model_fields) + len(Gebrek.model_computed_fields)

        # Check if all expected fields are present in the JSON output
        for field in expected_fields:
            assert (
                f'"{field}":' in json_str
            ), f"Expected field '{field}' not found in JSON output for {gebrek_class.__name__}"
