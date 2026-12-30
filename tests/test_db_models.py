"""Tests for the flat SQLAlchemy schemas."""

from typing import get_args

import pytest
from sqlalchemy import Text, create_engine, inspect
from sqlalchemy.orm import Session, configure_mappers

from tekstherkenning_ark import db_models, models_new
from tekstherkenning_ark.db_models import Base, OnverwachtResultaat, RakdeelInfo, Scheur

MODEL_NAMES = [name for name in db_models.__all__ if name != "Base"]
RAK_COLLECTIONS = {
    "boorweerstandsmetingen",
    "bovenbouwen",
    "gebreken",
    "gebreksomschrijvingen",
    "houtmonsters",
    "kespen",
    "nomic_document",
    "nomic_samenvattingen",
    "nomic_wijzigingen",
    "onderbouwen",
    "onderloopsheidschermen",
    "onverwachte_resultaten",
    "palen",
    "rakdeel_infos",
    "rakdelen",
    "toestand_onderdelen",
    "vloeren",
}


def test_all_pydantic_record_types_have_database_models() -> None:
    """Provide an ORM table for each supported concrete Pydantic record."""
    assert set(MODEL_NAMES) == set(models_new.__all__) - {"Gebrek", "GebrekVariant"}


@pytest.mark.parametrize("name", MODEL_NAMES)
def test_columns_match_declared_pydantic_fields(name: str) -> None:
    """Keep scalar fields in sync with their Pydantic counterparts."""
    model = getattr(models_new, name)
    mapper = inspect(getattr(db_models, name))
    omitted = RAK_COLLECTIONS if name == "Rak" else set()
    if issubclass(model, models_new.Gebrek):
        omitted = {"gebreksomschrijving"}
    extra = {"table_name", "row_id", "column_name"} if name == "OnverwachtResultaat" else set()

    assert set(mapper.columns.keys()) == (set(model.model_fields) - omitted) | extra | {"id"}
    for field_name, field in model.model_fields.items():
        if field_name in omitted:
            continue
        alternatives = set(get_args(field.annotation)) - {type(None)}
        if len(alternatives) > 1:
            assert isinstance(mapper.columns[field_name].type, Text), f"{name}.{field_name}"
        if field.default is None:
            assert mapper.columns[field_name].nullable, f"{name}.{field_name}"


def test_tables_have_no_relationships_foreign_keys_or_polymorphism() -> None:
    """All database records use independent tables."""
    configure_mappers()
    for mapper in Base.registry.mappers:
        assert mapper.inherits is None
        assert mapper.polymorphic_identity is None
        assert not mapper.relationships
        assert not mapper.local_table.foreign_keys
        assert not hasattr(mapper.class_, "from_nomic_df")
        assert not hasattr(mapper.class_, "from_nomic_row")


def test_plain_values_and_error_details_round_trip() -> None:
    """Store mixed values as strings and keep error details in a separate row."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        info = RakdeelInfo(rak_id="R1", rakdeel_id="D1", bouwjaar="1998", onderloopsheidscherm="NM")
        scheur = Scheur(rak_id="R1", rakdeel_id="D1", lengte_cm="ERR")
        session.add_all([info, scheur])
        session.flush()
        error = OnverwachtResultaat(
            rak_id="R1",
            rakdeel_id="D1",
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
    engine.dispose()
