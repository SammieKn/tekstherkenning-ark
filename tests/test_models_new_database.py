"""Tests for complete Rak database persistence."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from tekstherkenning_ark import db_models
from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import Base
from tekstherkenning_ark.enums import AansluitingStatus, NietBeschikbaar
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
def database(tmp_path: Path) -> Database:
    """Create an isolated database without running migrations."""
    database = Database(DatabaseSettings(local_db_file=tmp_path / "test.sqlite"))
    Base.metadata.create_all(database.engine)
    return database


def test_complete_rak_round_trips_with_errors_and_description_links(database: Database) -> None:
    """Preserve all record collections, source links, field errors and extras."""
    error = OnverwachtResultaat(rak_id="R1", waarde="bad", details="invalid", source={"line": 1})
    description = GebrekOmschrijving(
        rak_id="R1", rakdeel_id="A", codering="GB1", omschrijving="Scheur", figuurnummer="NM", extra="original"
    )
    unlisted_description = GebrekOmschrijving(rak_id="R1", codering="GB2", omschrijving="Hout", figuurnummer="")
    rak = Rak(
        raknaam="R1",
        totale_lengte_m=error,
        aantal_rakdelen="2",
        pagina="3",
        custom={"note": ["kept", 2]},
        rakdelen=[Rakdeel(rak_id="R1", rakdeel_id="A", omschrijving="ERR", bouwjaar=error, extra=42)],
        rakdeel_infos=[RakdeelInfo(rak_id="R1", rakdeel_id="A", bouwjaar=1900)],
        bovenbouwen=[Bovenbouw(rak_id="R1", materiaal="Metselwerk")],
        onderbouwen=[Onderbouw(rak_id="R1", materiaal="Hout")],
        vloeren=[Vloer(rak_id="R1", materiaal="Beton", is_meerdere_locaties=False)],
        onderloopsheidschermen=[Onderloopsheidscherm(rak_id="R1", is_meerdere_locaties=True)],
        palen=[
            Paal(
                rak_id="R1",
                paal_nummer="P1",
                diameter_haaks=error,
                diameter_parallel=10,
                diameter_gemiddeld=11,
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
                kesp_nummer="K1",
                hoogte_cm=10,
                breedte_cm=11,
                lengte_uitstekend_deel_cm=12,
                is_opsluitklos_aangetast=False,
            )
        ],
        houtmonsters=[Houtmonster(rak_id="R1", codering="H1", rak_code="R1", paal_nummer="P1", houtmonster_code="H1")],
        boorweerstandsmetingen=[
            Boorweerstandsmeting(
                rak_id="R1",
                rakdeel_id="A",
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
        gebreksomschrijvingen=[description],
        gebreken=[
            ScheurHout(rak_id="R1", gebreksomschrijving=unlisted_description, diepte_cm=2),
            ScheurMetselwerk(rak_id="R1", gebreksomschrijving=description, start_object_id="NM"),
            ScheurHout(rak_id="R1", gebreksomschrijving=description, diepte_cm=4),
        ],
        toestand_onderdelen=[ToestandOnderdeel(rak_id="R1", constructie_onderdeel="vloer", aangetast=error)],
        onverwachte_resultaten=[error],
    )

    rak.to_db(database)
    restored = Rak.from_db("R1", database)

    assert all(value for value in rak.__dict__.values() if isinstance(value, list))
    assert restored == rak
    assert restored.gebreken[1].gebreksomschrijving is restored.gebreksomschrijvingen[0]
    assert restored.gebreken[2].gebreksomschrijving is restored.gebreksomschrijvingen[0]
    assert restored.palen[0].aansluiting_status is AansluitingStatus.NIET_MEETBAAR
    assert restored.palen[0].positionering_aansluiting_cm is NietBeschikbaar.NIET_MEETBAAR
    paal_data = rak.palen[0].model_dump()
    paal_data["aansluiting_status"] = NietBeschikbaar.NIET_MEETBAAR
    assert Paal.model_validate(paal_data).aansluiting_status is AansluitingStatus.NIET_MEETBAAR
    assert isinstance(restored.gebreken[1], ScheurMetselwerk)
    assert restored.gebreken[1].start_object_id is NietBeschikbaar.NIET_MEETBAAR


def test_invalid_integer_fields_round_trip_as_unexpected_results(database: Database) -> None:
    """Preserve invalid numeric fields, including errors on the rak itself."""
    rak = Rak(
        raknaam="R1",
        totale_lengte_m=1,
        pagina="invalid page",
        aantal_rakdelen="invalid count",
        rakdelen=[Rakdeel(rak_id="R1", rakdeel_id="A", pagina="invalid child page")],
    )
    rak.to_db(database)
    restored = Rak.from_db("R1", database)
    assert restored == rak
    assert isinstance(restored.pagina, OnverwachtResultaat)
    assert isinstance(restored.aantal_rakdelen, OnverwachtResultaat)
    assert isinstance(restored.rakdelen[0].pagina, OnverwachtResultaat)


def test_rak_writes_are_atomic_and_do_not_replace_existing_records(database: Database) -> None:
    """Reject duplicate names and roll back invalid child records."""
    original = Rak(raknaam="R1", totale_lengte_m=12)
    original.to_db(database)
    with pytest.raises(ValueError, match="already exists"):
        Rak(raknaam="R1", totale_lengte_m=20).to_db(database)
    assert Rak.from_db("R1", database) == original
    other = Rak(raknaam="OTHER", totale_lengte_m=5, rakdelen=[Rakdeel(rak_id="OTHER", rakdeel_id="A")])
    other.to_db(database)
    assert Rak.from_db("R1", database) == original
    assert Rak.from_db("OTHER", database) == other

    invalid = Rak(raknaam="R2", totale_lengte_m=1, rakdelen=[Rakdeel(rak_id="R1", rakdeel_id="A")])
    with pytest.raises(ValueError, match="conflicting rak_id"):
        invalid.to_db(database)
    with pytest.raises(LookupError, match="R2"):
        Rak.from_db("R2", database)


def test_error_reference_cannot_silently_point_to_another_rak(database: Database) -> None:
    """Reject inconsistent rak-level error references on read."""
    Rak(raknaam="R1", totale_lengte_m=1).to_db(database)
    Rak(raknaam="R2", totale_lengte_m=2).to_db(database)
    with database.session_factory.begin() as session:
        session.add(
            db_models.OnverwachtResultaat(
                rak_id="R1", rak_row_id="R2", table_name="rakken", column_name="pagina", waarde="invalid"
            )
        )
    with pytest.raises(ValueError, match="references another rak"):
        Rak.from_db("R1", database)


def test_non_json_extra_values_fail_without_persisting_the_rak(database: Database) -> None:
    """Do not silently discard unsupported extra values."""
    rak = Rak(raknaam="R1", totale_lengte_m=1, extra={1, 2})
    with pytest.raises(ValidationError):
        rak.to_db(database)
    with pytest.raises(LookupError, match="R1"):
        Rak.from_db("R1", database)


def test_source_records_require_a_rak_identifier() -> None:
    """Do not allow records without an owning rak."""
    with pytest.raises(ValidationError, match="rak_id"):
        Rakdeel.model_validate({"rakdeel_id": "A"})
