"""Tests for the flat SQLAlchemy schemas."""

from collections.abc import Iterator
from typing import get_args

import pytest
from sqlalchemy import Text, create_engine, inspect
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, configure_mappers

from tekstherkenning_ark import db_models, models_new
from tekstherkenning_ark.db_models import (
    Base,
    GebrekOmschrijving,
    OnverwachtResultaat,
    Rak,
    Rakdeel,
    RakdeelInfo,
    Scheur,
)

MODEL_NAMES = [name for name in db_models.__all__ if name != "Base"]
RAK_COLLECTIONS = {
    "boorweerstandsmetingen",
    "bovenbouwen",
    "gebreken",
    "gebreksomschrijvingen",
    "houtmonsters",
    "kespen",
    "onderbouwen",
    "onderloopsheidschermen",
    "onverwachte_resultaten",
    "palen",
    "rakdeel_infos",
    "rakdelen",
    "toestand_onderdelen",
    "vloeren",
}


@pytest.fixture
def connection() -> Iterator[Connection]:
    """Provide an isolated SQLite schema with foreign-key enforcement enabled."""
    engine = create_engine("sqlite://")
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(connection)
        connection.commit()
        yield connection
    engine.dispose()


def test_all_pydantic_record_types_have_database_models() -> None:
    """Provide an ORM table for each supported concrete Pydantic record."""
    assert set(MODEL_NAMES) == set(models_new.__all__) - {"Gebrek", "GebrekVariant", "NomicRecord"}


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_columns_match_declared_pydantic_fields(name: str) -> None:
    """Keep scalar fields in sync with their Pydantic counterparts."""
    model = getattr(models_new, name)
    mapper = inspect(getattr(db_models, name))
    omitted = RAK_COLLECTIONS if name == "Rak" else set()
    if issubclass(model, models_new.Gebrek):
        omitted = {"gebreksomschrijving"}
    if name == "RakdeelInfo":
        omitted = {"rakdeel"}
    extra = {"extra_data"} if name == "Rak" else {"id", "extra_data"}
    if name == "OnverwachtResultaat":
        extra |= {"table_name", "row_id", "rak_row_id", "column_name", "is_listed"}
    if name == "GebrekOmschrijving":
        extra.add("is_listed")
    if name == "RakdeelInfo":
        extra.add("rakdeel_id")
    if issubclass(model, models_new.Gebrek):
        extra |= {"gebreksomschrijving_id", "volgorde"}

    assert set(mapper.columns.keys()) == (set(model.model_fields) - omitted) | extra
    for field_name, field in model.model_fields.items():
        if field_name in omitted:
            continue
        alternatives = set(get_args(field.annotation)) - {type(None)}
        if len(alternatives) > 1:
            assert isinstance(mapper.columns[field_name].type, Text), f"{name}.{field_name}"
        if field.default is None:
            assert mapper.columns[field_name].nullable, f"{name}.{field_name}"


def test_tables_have_expected_foreign_keys_and_no_orm_relationships() -> None:
    """Foreign keys reference the rak and classified records' sources."""
    configure_mappers()
    assert [column.key for column in inspect(Rak).primary_key] == ["raknaam"]
    for mapper in Base.registry.mappers:
        assert mapper.inherits is None
        assert mapper.polymorphic_identity is None
        assert not mapper.relationships
        assert not hasattr(mapper.class_, "from_nomic_df")
        assert not hasattr(mapper.class_, "from_nomic_row")
        expected = set()
        if "rak_id" in mapper.columns:
            expected.add(("rak_id", "rakken.raknaam"))
            assert next(iter(mapper.columns["rak_id"].foreign_keys)).onupdate == "CASCADE"
        if "gebreksomschrijving_id" in mapper.columns:
            expected.add(("gebreksomschrijving_id", "gebrek_omschrijvingen.id"))
        if mapper.class_ is RakdeelInfo:
            expected.add(("rakdeel_id", "rakdelen.id"))
        if "rak_row_id" in mapper.columns:
            expected.add(("rak_row_id", "rakken.raknaam"))
        assert {(fk.parent.key, fk.target_fullname) for fk in mapper.local_table.foreign_keys} == expected


def test_foreign_keys_enforce_links_and_cascade_rak_rename(connection: Connection) -> None:
    """Reject missing references and propagate a rak name change."""
    with Session(connection) as session:
        rak = Rak(raknaam="R1", totale_lengte_m="12.5")
        session.add(rak)
        session.flush()
        description = GebrekOmschrijving(rak_id="R1", codering="GB1", omschrijving="Scheur", figuurnummer="")
        session.add(description)
        source = Rakdeel(rak_id="R1", rakdeel_name="D1")
        session.add(source)
        session.flush()
        info = RakdeelInfo(rak_id="R1", rakdeel_name="D1", rakdeel_id=source.id)
        scheur = Scheur(rak_id="R1", gebreksomschrijving_id=description.id)
        session.add_all([info, scheur])
        session.commit()

        rak.raknaam = "R2"
        session.commit()
        session.expire_all()
        assert session.get(Rak, "R1") is None
        assert session.get(Rak, "R2") is not None
        assert info.rak_id == "R2"
        assert description.rak_id == "R2"
        assert scheur.rak_id == "R2"
        assert scheur.gebreksomschrijving_id == description.id

        session.add(RakdeelInfo(rak_id="missing", rakdeel_id=source.id))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        session.delete(description)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        session.add(Scheur(rak_id="R2", gebreksomschrijving_id=-1))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        session.add(RakdeelInfo(rak_id="R2", rakdeel_id=-1))
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        saved_rak = session.get(Rak, "R2")
        assert saved_rak is not None
        session.delete(saved_rak)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_error_records_use_a_string_reference_for_rak_rows(connection: Connection) -> None:
    """Rak error locations use rak_row_id rather than an integer row ID."""
    with Session(connection) as session:
        session.add(Rak(raknaam="R1", totale_lengte_m="ERR"))
        session.flush()
        session.add(
            OnverwachtResultaat(
                rak_id="R1", table_name="rakken", rak_row_id="R1", column_name="totale_lengte_m", waarde="bad"
            )
        )
        session.commit()
        rak = session.get(Rak, "R1")
        assert rak is not None
        rak.raknaam = "R2"
        session.commit()
        error = session.query(OnverwachtResultaat).one()
        assert (error.rak_id, error.rak_row_id) == ("R2", "R2")
        session.add(
            OnverwachtResultaat(
                rak_id="R2", table_name="rakken", row_id=1, column_name="totale_lengte_m", waarde="bad"
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()


def test_plain_values_and_error_details_round_trip(connection: Connection) -> None:
    """Store mixed values as strings and keep error details in a separate row."""
    with Session(connection) as session:
        session.add(Rak(raknaam="R1", totale_lengte_m="12.5"))
        session.flush()
        source = Rakdeel(rak_id="R1", rakdeel_name="D1")
        session.add(source)
        session.flush()
        info = RakdeelInfo(
            rak_id="R1", rakdeel_name="D1", rakdeel_id=source.id, bouwjaar="1998", onderloopsheidscherm="NM"
        )
        scheur = Scheur(rak_id="R1", rakdeel_name="D1", lengte_cm="ERR")
        session.add_all([info, scheur])
        session.flush()
        error = OnverwachtResultaat(
            rak_id="R1",
            rakdeel_name="D1",
            table_name=Scheur.__tablename__,
            row_id=scheur.id,
            column_name="lengte_cm",
            waarde={"input": "onbekend"},
        )
        session.add(error)
        session.commit()
        session.expire_all()

        loaded_info = session.get(RakdeelInfo, info.id)
        loaded_scheur = session.get(Scheur, scheur.id)
        loaded_error = session.get(OnverwachtResultaat, error.id)
        assert loaded_info is not None
        assert loaded_scheur is not None
        assert loaded_error is not None
        assert loaded_info.bouwjaar == "1998"
        assert loaded_info.onderloopsheidscherm == "NM"
        assert loaded_scheur.lengte_cm == "ERR"
        assert (loaded_error.table_name, loaded_error.row_id, loaded_error.column_name) == (
            "scheuren",
            scheur.id,
            "lengte_cm",
        )
        assert loaded_error.waarde == {"input": "onbekend"}
