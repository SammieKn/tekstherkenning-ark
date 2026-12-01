"""Tests for preserving source Nomic defect descriptions."""

import pandas as pd
import pytest

from tekstherkenning_ark.models import GebrekOmschrijving


def test_from_nomic_df_preserves_rows_and_routes_components() -> None:
    """Keep source fields and row order when grouping descriptions."""
    frame = pd.DataFrame(
        [
            {
                "rakdeel_id": "Constructie A",
                "model_pad": "onderbouw/palen",
                "codering": "TESTRAK/P1.1/GB",
                "omschrijving": "Eerste gebrek",
                "figuurnummer": "1",
                "citaat": "brontekst",
            },
            {
                "rakdeel_id": "Constructie A",
                "model_pad": "onderbouw/palen",
                "codering": "TESTRAK/P1.1/GB2",
                "omschrijving": "Tweede gebrek",
                "figuurnummer": None,
                "citaat": "andere brontekst",
            },
        ]
    )

    descriptions = GebrekOmschrijving.from_nomic_df(frame)[("Constructie A", "onderbouw/palen", "P1.1")]

    assert [description.omschrijving for description in descriptions] == ["Eerste gebrek", "Tweede gebrek"]
    assert descriptions[0].model_dump()["citaat"] == "brontekst"
    assert descriptions[1].figuurnummer == ""


def test_from_nomic_df_rejects_missing_required_columns() -> None:
    """Report invalid input rather than discarding descriptions."""
    with pytest.raises(ValueError, match="gebrekomschrijvingen.csv is missing required columns"):
        GebrekOmschrijving.from_nomic_df(pd.DataFrame())


def test_from_nomic_df_preserves_all_source_columns_in_json() -> None:
    """Keep Nomic source and extra columns when serializing a description."""
    row = {
        "rak_id": "RAK",
        "rakdeel_id": "Constructie A",
        "model_pad": " /Bovenbouw/ ",
        "codering": "GB1",
        "omschrijving": "Beschrijving",
        "figuurnummer": "001",
        "bron_rij": "GB1 | Beschrijving",
        "bron": "bron",
        "pagina": 7,
        "extractie_id": "0003",
        "extra_leeg": pd.NA,
    }

    descriptions = GebrekOmschrijving.from_nomic_df(pd.DataFrame([row]))
    description = descriptions[("Constructie A", "bovenbouw", "")][0]
    restored = GebrekOmschrijving.model_validate_json(description.model_dump_json())

    assert restored.model_dump() == {**row, "extra_leeg": None}
