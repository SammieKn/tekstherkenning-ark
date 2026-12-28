import pandas as pd
from openpyxl import load_workbook

from tekstherkenning_ark.enums import MateriaalBovenbouw
from tekstherkenning_ark.export_utils import gebreken_dataframes, remove_unsafe_values_for_excel


def test_excelveilige_dataframe_verwijdert_xml_ongeldige_tekens(tmp_path):
    """Controleer dat opgeschoonde DataFrames veilig naar een leesbaar Excel-bestand schrijven."""
    dataframe = pd.DataFrame({"kop\ufffe": ["tekst\x00\ufffe\ud800", "behouden\ttekst"]})

    veilig_dataframe = remove_unsafe_values_for_excel(dataframe)
    excel_pad = tmp_path / "uitvoer.xlsx"
    veilig_dataframe.to_excel(excel_pad, engine="openpyxl", index=False)

    werkboek = load_workbook(excel_pad)
    werkblad = werkboek.active

    assert werkblad["A1"].value == "kop"
    assert werkblad["A2"].value == "tekst"
    assert werkblad["A3"].value == "behouden\ttekst"
    assert dataframe.columns[0] == "kop\ufffe"


def test_excel_safe_dataframe_converts_enum_members_and_names_to_values() -> None:
    """Convert both Enum instances and their string representations to enum values."""
    dataframe = pd.DataFrame(
        {
            "materiaal": [MateriaalBovenbouw.METSELWERK, "MateriaalBovenbouw.METSELWERK"],
            "diameter_haaks": ["NietBeschikbaar.LEEG", "NietBeschikbaar.NIET_MEETBAAR"],
        }
    )

    veilig_dataframe = remove_unsafe_values_for_excel(dataframe)

    assert veilig_dataframe["materiaal"].tolist() == ["Metselwerk", "Metselwerk"]
    assert veilig_dataframe["diameter_haaks"].tolist() == ["", "NM"]


def test_nomic_defect_export_still_flattens_source_line_breaks_by_default() -> None:
    """Keep the original Nomic export behavior when preserving newlines is not requested."""
    dataframes = gebreken_dataframes([{"gebrek_type": "Scheur", "omschrijving": "eerste\ntweede"}])

    assert dataframes["gebreken"].loc[0, "omschrijving"] == "eerste tweede"
    assert dataframes["gebreken_Scheur"].loc[0, "omschrijving"] == "eerste tweede"
