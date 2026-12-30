"""Tests for converting Nomic CSV rows into database objects."""

from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pandas as pd
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session

from tekstherkenning_ark.db_models import (
    Base,
    Boorweerstandsmeting,
    Bovenbouw,
    GebrekOmschrijving,
    Houtmonster,
    Kesp,
    Onderbouw,
    Paal,
    Rak,
    Rakdeel,
    ToestandOnderdeel,
)
from tekstherkenning_ark.enums import AansluitingStatus, MateriaalBovenbouw, MateriaalOnderbouw, NietBeschikbaar
from tekstherkenning_ark.models.nomic import Nomic

PAAL_ROW = {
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
    "is_scheefstand": "false",
    "is_paalbreuk": "ja",
    "is_aantasting": "",
    "aansluiting_status": "G",
    "positionering_aansluiting_cm": "",
    "opmerkingen": "Paalnotitie",
}

KESP_ROW = {
    "rakdeel_id": "Constructie A",
    "kesp_nummer": "K1",
    "hoogte_cm": "20",
    "breedte_cm": "25",
    "hoek_tov_lengte_as_graden": "",
    "lengte_uitstekend_deel_cm": "30",
    "mate_inknijping_cm": "",
    "indrukking_paal_in_kesp": "",
    "is_opsluitklos_aanwezig": "ja",
    "is_opsluitklos_aangetast": "nee",
    "is_vervormd": "",
    "is_aangetast": "true",
    "opmerkingen": "",
}

HOUTMONSTER_ROW = {
    "rakdeel_id": "Constructie A",
    "codering": "HM1",
    "rak_code": "TESTRAK",
    "paal_nummer": "P1.1",
    "houtmonster_code": "1",
    "diameter_paal_ter_hoogte_houtmonster_mm": "240",
    "hoogte_onder_nap_cm": "",
    "hoogte_tov_onderzijde_fundering_cm": "15",
    "is_wankant_aanwezig": "ja",
    "datum_monstername": "2025-01-15",
    "is_aangetast": "false",
    "stichtingjaar": "",
    "opmerkingen": "",
}

BOORWEERSTAND_ROW = {
    "rak_id": "TESTRAK",
    "rakdeel_id": "Constructie A",
    "codering": "BM1",
    "rak_code": "TESTRAK",
    "paal_nummer": "P1.1",
    "bma_nummer": "18",
    "diameter_paal_mm": "240",
    "hoogte_onder_nap_cm": "108",
    "hoogte_tov_onderzijde_fundering_cm": "15",
    "datum_meting": "2025-01-15",
    "resultaat_tekst": "Meetresultaat",
    "pagina": "28",
    "bron": "bron",
    "bron_rij": "bronrij",
}


@pytest.mark.parametrize(
    "model_type, row, expected",
    [
        (Rak, {"raknaam": "TESTRAK", "totale_lengte_m": "12.5", "opmerkingen": ""}, {"totale_lengte_m": 12.5}),
        (
            Rakdeel,
            {
                "rak_id": "TESTRAK",
                "rakdeel_id": "Constructie A",
                "omschrijving": "Betonnen constructie",
                "bouwjaar": "1998",
                "lengte_m_omschrijving": "12.5",
                "opmerkingen": "Notitie",
            },
            {"rakdeel_id": "Constructie A", "bouwjaar": 1998, "lengte_m_omschrijving": 12.5, "opmerkingen": "Notitie"},
        ),
        (
            Bovenbouw,
            {
                "rakdeel_id": "Constructie A",
                "materiaal": "Metselwerk",
                "bovenkant_deksteen_cm_tov_nap": "10",
                "opmerkingen": "",
            },
            {"materiaal": MateriaalBovenbouw.METSELWERK, "bovenkant_deksteen_cm_tov_nap": 10.0},
        ),
        (
            Onderbouw,
            {"rakdeel_id": "Constructie A", "materiaal": "Hout", "materiaal_fundering": "Beton", "opmerkingen": ""},
            {"materiaal": MateriaalOnderbouw.HOUT},
        ),
        (Paal, PAAL_ROW, {"diameter_haaks": 200, "is_paalbreuk": True, "aansluiting_status": AansluitingStatus.GOED}),
        (Kesp, KESP_ROW, {"hoogte_cm": 20, "is_opsluitklos_aanwezig": True, "is_opsluitklos_aangetast": False}),
        (Houtmonster, HOUTMONSTER_ROW, {"diameter_paal_ter_hoogte_houtmonster_mm": 240, "is_wankant_aanwezig": True}),
        (Boorweerstandsmeting, BOORWEERSTAND_ROW, {"diameter_paal_mm": 240, "pagina": 28}),
        (
            ToestandOnderdeel,
            {"rakdeel_id": "Constructie A", "model_pad": "bovenbouw", "onderdeel": "Metselwerk", "aangetast": "ja"},
            {"constructie_onderdeel": "Metselwerk", "aangetast": True},
        ),
        (
            GebrekOmschrijving,
            {
                "rakdeel_id": "Constructie A",
                "model_pad": "bovenbouw",
                "codering": "GB1",
                "omschrijving": "Scheur",
                "figuurnummer": "2",
            },
            {"codering": "GB1", "omschrijving": "Scheur", "figuurnummer": "2"},
        ),
    ],
)
def test_from_nomic_row_and_dataframe_create_unattached_objects(
    model_type: type[Any], row: dict[str, object], expected: dict[str, object]
) -> None:
    """Convert each CSV-backed model and leave database identifiers unset."""
    data = {**row, "bron_extra": "source"}
    frame = pd.DataFrame([data, data])

    assert "from_nomic_row" in model_type.__dict__
    assert "from_nomic_df" in model_type.__dict__
    objects = model_type.from_nomic_df(frame)
    single = model_type.from_nomic_row(frame.iloc[0])

    assert len(objects) == 2
    for obj in [single, *objects]:
        assert isinstance(obj, model_type)
        assert inspect(obj).transient
        assert obj.id is None
        assert obj.extra_data["bron_extra"] == "source"
        for field, value in expected.items():
            assert getattr(obj, field) == value
        for column in inspect(model_type).column_attrs:
            if any(item.foreign_keys for item in column.columns):
                assert getattr(obj, column.key) is None
    if "rakdeel_id" in row and model_type is not Rakdeel:
        assert single.extra_data["rakdeel_id"] == "Constructie A"


def test_from_nomic_dataframe_preserves_row_order_and_empty_values() -> None:
    """Keep row order and parse missing and unavailable values using the Nomic rules."""
    frame = pd.DataFrame([PAAL_ROW, {**PAAL_ROW, "paal_nummer": "P1.2", "diameter_haaks": "NM"}])

    palen = Paal.from_nomic_df(frame)

    assert [paal.paal_nummer for paal in palen] == ["P1.1", "P1.2"]
    assert palen[1].diameter_haaks is NietBeschikbaar.NIET_MEETBAAR
    assert palen[0].is_aantasting is NietBeschikbaar.LEEG
    assert Paal.from_nomic_df(frame.iloc[:0]) == []


def test_from_nomic_dataframe_calls_row_constructor(monkeypatch: pytest.MonkeyPatch) -> None:
    """Convert each source row through the model's row constructor."""
    convert_row = Mock(wraps=Rak.from_nomic_row)
    monkeypatch.setattr(Rak, "from_nomic_row", convert_row)
    frame = pd.DataFrame(
        [
            {"raknaam": "R1", "totale_lengte_m": "1", "opmerkingen": ""},
            {"raknaam": "R2", "totale_lengte_m": "2", "opmerkingen": ""},
        ]
    )

    rakken = Rak.from_nomic_df(frame)

    assert [rak.raknaam for rak in rakken] == ["R1", "R2"]
    assert convert_row.call_count == 2


def test_from_nomic_dataframe_reads_artifact_and_round_trips_without_foreign_keys(tmp_path: Path) -> None:
    """Convert an exported artifact and persist its scalar data without relationships."""
    pd.DataFrame([{**PAAL_ROW, "bron": "source"}]).to_csv(tmp_path / "palen.csv", index=False)
    artifact = Nomic.from_csvs(tmp_path).artifacts[0]
    paal = Paal.from_nomic_df(artifact.to_dataframe())[0]
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        session.add(paal)
        session.commit()
        loaded = session.get(Paal, paal.id)
        assert loaded is not None
        assert loaded.paal_nummer == "P1.1"
        assert loaded.diameter_haaks == 200
        assert loaded.is_paalbreuk is True
        assert loaded.aansluiting_status == AansluitingStatus.GOED
        assert loaded.extra_data["rakdeel_id"] == "Constructie A"
        assert loaded.extra_data["bron"] == "source"
        assert loaded.rak_id is None
        assert loaded.onderbouw_id is None
    engine.dispose()


def test_from_nomic_row_rejects_invalid_values() -> None:
    """Do not silently replace an incompatible CSV value with a database default."""
    with pytest.raises(ValueError, match=r"Invalid numeric value.*not-a-number"):
        Paal.from_nomic_row(pd.Series({**PAAL_ROW, "diameter_haaks": "not-a-number"}))
    with pytest.raises(ValueError, match="Invalid numeric value"):
        Paal.from_nomic_row(pd.Series({**PAAL_ROW, "afstand_frontwand_cm": "'-15"}))
    with pytest.raises(ValueError, match=r"Invalid boolean value"):
        ToestandOnderdeel.from_nomic_row(
            pd.Series({"rakdeel_id": "A", "onderdeel": "Metselwerk", "aangetast": "onbekende waarde"})
        )
    with pytest.raises(ValueError, match=r"Invalid boolean value"):
        ToestandOnderdeel.from_nomic_row(pd.Series({"rakdeel_id": "A", "onderdeel": "Metselwerk", "aangetast": 2}))


def test_from_nomic_row_rejects_unavailable_values_in_plain_sql_columns() -> None:
    """Do not put unavailable marker strings into integer and boolean columns."""
    with pytest.raises(ValueError, match="Invalid numeric value"):
        Houtmonster.from_nomic_row(pd.Series({**HOUTMONSTER_ROW, "stichtingjaar": "NM"}))
    with pytest.raises(ValueError, match="Invalid boolean value"):
        Houtmonster.from_nomic_row(pd.Series({**HOUTMONSTER_ROW, "is_aangetast": "NM"}))


def test_from_nomic_row_converts_dataframe_inferred_numbers_in_text_fields() -> None:
    """Keep numeric-looking CSV identifiers as text in string database columns."""
    measurement = Boorweerstandsmeting.from_nomic_row(pd.Series({**BOORWEERSTAND_ROW, "bma_nummer": 159}))

    assert measurement.bma_nummer == "159"


def test_from_nomic_row_preserves_missing_extra_values_as_null() -> None:
    """Retained source data can be serialized as JSON even when a value is missing."""
    rak = Rak.from_nomic_row(
        pd.Series({"raknaam": "R1", "totale_lengte_m": "1.5", "opmerkingen": "", "bron": float("nan")})
    )

    assert rak.extra_data["bron"] is None


def test_from_nomic_dataframe_rejects_duplicate_columns() -> None:
    """Duplicate input columns must not silently overwrite source data."""
    with pytest.raises(ValueError, match="columns must be unique"):
        Rak.from_nomic_df(pd.DataFrame([["R1", "R2"]], columns=["raknaam", "raknaam"]))
