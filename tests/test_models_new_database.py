"""Tests for complete Rak database persistence."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from tekstherkenning_ark import db_models
from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import Base
from tekstherkenning_ark.enums import AansluitingStatus, MateriaalBovenbouw, MateriaalFundering, NietBeschikbaar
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
from tekstherkenning_ark.models_new import database as model_database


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
        rak_id="R1", rakdeel_name="A", codering="GB1", omschrijving="Scheur", figuurnummer="NM", extra="original"
    )
    unlisted_description = GebrekOmschrijving(rak_id="R1", codering="GB2", omschrijving="Hout", figuurnummer="")
    source = Rakdeel(rak_id="R1", rakdeel_name="A", omschrijving="ERR", bouwjaar=error, extra=42)
    rak = Rak(
        raknaam="R1",
        totale_lengte_m=error,
        nomic_aantal_rakdelen="2",
        pagina="3",
        custom={"note": ["kept", 2]},
        rakdelen=[source],
        rakdeel_infos=[RakdeelInfo(rak_id="R1", rakdeel_name="A", rakdeel=source, bouwjaar=1900)],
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
    assert restored.rakdeel_infos[0].rakdeel is restored.rakdelen[0]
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
        nomic_aantal_rakdelen="invalid count",
        rakdelen=[Rakdeel(rak_id="R1", rakdeel_name="A", pagina="invalid child page")],
    )
    rak.to_db(database)
    restored = Rak.from_db("R1", database)
    assert restored == rak
    assert isinstance(restored.pagina, OnverwachtResultaat)
    assert isinstance(restored.nomic_aantal_rakdelen, OnverwachtResultaat)
    assert isinstance(restored.rakdelen[0].pagina, OnverwachtResultaat)


def test_rak_writes_are_atomic_and_do_not_replace_existing_records(database: Database) -> None:
    """Reject duplicate names and roll back invalid child records."""
    original = Rak(raknaam="R1", totale_lengte_m=12)
    original.to_db(database)
    with pytest.raises(ValueError, match="already exists"):
        Rak(raknaam="R1", totale_lengte_m=20).to_db(database)
    assert Rak.from_db("R1", database) == original
    other = Rak(raknaam="OTHER", totale_lengte_m=5, rakdelen=[Rakdeel(rak_id="OTHER", rakdeel_name="A")])
    other.to_db(database)
    assert Rak.from_db("R1", database) == original
    assert Rak.from_db("OTHER", database) == other

    invalid = Rak(raknaam="R2", totale_lengte_m=1, rakdelen=[Rakdeel(rak_id="R1", rakdeel_name="A")])
    with pytest.raises(ValueError, match="conflicting rak_id"):
        invalid.to_db(database)
    with pytest.raises(LookupError, match="R2"):
        Rak.from_db("R2", database)


@pytest.mark.parametrize("problem", ["unlisted", "different_rak", "changed_identifier"])
def test_invalid_rakdeel_info_references_roll_back_writes(database: Database, problem: str) -> None:
    """Reject invalid source references without persisting any part of the rak."""
    source = Rakdeel(rak_id="R1", rakdeel_name="A")
    if problem == "unlisted":
        linked = Rakdeel(rak_id="R1", rakdeel_name="A", omschrijving="different")
    elif problem == "different_rak":
        linked = Rakdeel(rak_id="R2", rakdeel_name="A")
    else:
        linked = source
    info = RakdeelInfo(rak_id=linked.rak_id, rakdeel_name="A", rakdeel=linked)
    rak = Rak(raknaam="R1", totale_lengte_m=1, rakdelen=[source])
    rak.rakdeel_infos.append(info)
    if problem == "changed_identifier":
        info.rakdeel_name = "B"
    with pytest.raises(ValueError, match="unknown rakdeel_name|conflict"):
        rak.to_db(database)
    with pytest.raises(LookupError, match="R1"):
        Rak.from_db("R1", database)


@pytest.mark.parametrize("problem", ["different_rak", "changed_identifier"])
def test_database_read_rejects_inconsistent_rakdeel_info_links(database: Database, problem: str) -> None:
    """Do not reconstruct an info with another rak's source or conflicting IDs."""
    source = Rakdeel(rak_id="R1", rakdeel_name="A")
    Rak(raknaam="R1", totale_lengte_m=1, rakdelen=[source]).to_db(database)
    other = Rakdeel(rak_id="R2", rakdeel_name="A")
    Rak(raknaam="R2", totale_lengte_m=1, rakdelen=[other]).to_db(database)
    with database.session_factory.begin() as session:
        rak_id = "R2" if problem == "different_rak" else "R1"
        row = session.query(db_models.Rakdeel).filter_by(rak_id=rak_id).one()
        identifier = "B" if problem == "changed_identifier" else "A"
        session.add(db_models.RakdeelInfo(rak_id="R1", rakdeel_name=identifier, rakdeel_id=row.id))
    with pytest.raises(ValueError, match="outside rak|conflict"):
        Rak.from_db("R1", database)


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
        Rakdeel.model_validate({"rakdeel_name": "A"})


def test_backfill_persists_missing_components_and_preserves_existing_data(database: Database) -> None:
    """Backfill only empty fields and absent records, without changing unrelated data."""
    error = OnverwachtResultaat(rak_id="R1", waarde="unknown", details="invalid")
    description = GebrekOmschrijving(rak_id="R1", codering="D1", omschrijving="Crack", figuurnummer="")
    first = Rakdeel(rak_id="R1", rakdeel_name="A", bouwjaar=error, extra="kept")
    second = Rakdeel(rak_id="R1", rakdeel_name="B")
    original = Rak(
        raknaam="R1",
        totale_lengte_m=12,
        opmerkingen="Keep this",
        rakdelen=[
            first,
            second,
        ],
        rakdeel_infos=[
            RakdeelInfo(
                rak_id="R1",
                rakdeel_name="A",
                rakdeel=first,
                bouwjaar=1900,
                lengte_rakdeel=10,
                materiaal_bovenbouw="Metselwerk",
                materiaal_fundering="Hout",
                materiaal_vloer="Hout",
                onderloopsheidscherm=True,
            ),
            RakdeelInfo(rak_id="R1", rakdeel_name="B", rakdeel=second, bouwjaar=1950, onderloopsheidscherm=False),
        ],
        bovenbouwen=[Bovenbouw(rak_id="R1", rakdeel_name="A", materiaal="Beton", opmerkingen="do not change")],
        onderbouwen=[Onderbouw(rak_id="R1", rakdeel_name="A", materiaal="Hout")],
        gebreksomschrijvingen=[description],
        gebreken=[ScheurHout(rak_id="R1", gebreksomschrijving=description, diepte_cm=2)],
    )
    other = Rak(raknaam="OTHER", totale_lengte_m=5)
    original.to_db(database)
    other.to_db(database)

    expected = Rak.from_db("R1", database)
    expected.generate_structural_components()
    model_database.backfill_structural_components("R1", database, Rak)
    restored = Rak.from_db("R1", database)
    assert restored == expected
    assert restored.rakdelen[0].bouwjaar == error
    assert restored.rakdelen[0].lengte_m_omschrijving == 10
    assert restored.rakdelen[1].bouwjaar == 1950
    assert restored.bovenbouwen[0].materiaal is MateriaalBovenbouw.BETON
    assert restored.bovenbouwen[0].opmerkingen == "do not change"
    assert restored.onderbouwen[0].materiaal_fundering is MateriaalFundering.HOUT
    assert [item.rakdeel_name for item in restored.vloeren] == ["A"]
    assert [item.rakdeel_name for item in restored.onderloopsheidschermen] == ["A"]
    assert restored.gebreken[0].gebreksomschrijving is restored.gebreksomschrijvingen[0]
    assert Rak.from_db("OTHER", database) == other

    model_database.backfill_structural_components("R1", database, Rak)
    assert Rak.from_db("R1", database) == restored


def test_backfill_rolls_back_all_changes_on_database_failure(
    database: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An error after inserting a component must also roll back enriched rakdelen."""
    source = Rakdeel(rak_id="R1", rakdeel_name="A")
    original = Rak(
        raknaam="R1",
        totale_lengte_m=1,
        rakdelen=[source],
        rakdeel_infos=[RakdeelInfo(rak_id="R1", rakdeel_name="A", rakdeel=source, bouwjaar=1900)],
    )
    original.to_db(database)
    save_row = model_database._save_row

    def fail_on_onderbouw(*args: object, **kwargs: object) -> db_models.Base:
        if args[2] is db_models.Onderbouw:
            raise RuntimeError("Simulated database failure")
        return save_row(*args, **kwargs)

    monkeypatch.setattr(model_database, "_save_row", fail_on_onderbouw)
    with pytest.raises(RuntimeError, match="Simulated database failure"):
        model_database.backfill_structural_components("R1", database, Rak)
    assert Rak.from_db("R1", database) == original


def test_backfill_rejects_missing_rak(database: Database) -> None:
    """Fail explicitly when the selected rak does not exist."""
    with pytest.raises(LookupError, match="missing"):
        model_database.backfill_structural_components("missing", database, Rak)


def test_concurrent_backfills_do_not_duplicate_components(database: Database, monkeypatch: pytest.MonkeyPatch) -> None:
    """Serialize backfills before reading a rak on SQLite."""
    source = Rakdeel(rak_id="R1", rakdeel_name="A")
    Rak(
        raknaam="R1",
        totale_lengte_m=1,
        rakdelen=[source],
        rakdeel_infos=[RakdeelInfo(rak_id="R1", rakdeel_name="A", rakdeel=source, materiaal_vloer="Hout")],
    ).to_db(database)
    original_read = model_database._read_rak
    first_read = Event()
    second_read = Event()
    release_first = Event()
    guard = Lock()
    calls = 0

    def blocked_read(session: Session, raknaam: str, rak_type: type[Rak]) -> Rak:
        nonlocal calls
        with guard:
            calls += 1
            number = calls
        if number == 1:
            first_read.set()
            if not release_first.wait(timeout=10):
                raise TimeoutError("Timed out waiting to release the first backfill")
        else:
            second_read.set()
        return original_read(session, raknaam, rak_type)

    monkeypatch.setattr(model_database, "_read_rak", blocked_read)
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(model_database.backfill_structural_components, "R1", database, Rak)
        try:
            assert first_read.wait(timeout=5)
            second = executor.submit(model_database.backfill_structural_components, "R1", database, Rak)
            assert not second_read.wait(timeout=0.25)
        finally:
            release_first.set()
        first.result(timeout=10)
        second.result(timeout=10)
    assert second_read.is_set()
    monkeypatch.setattr(model_database, "_read_rak", original_read)
    rak = Rak.from_db("R1", database)
    assert len(rak.bovenbouwen) == len(rak.onderbouwen) == len(rak.vloeren) == 1
