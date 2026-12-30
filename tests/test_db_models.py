"""Tests for independent database models and their relationships."""

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session, configure_mappers, selectinload

from tekstherkenning_ark.db_models import (
    Base,
    Bovenbouw,
    BuikInWand,
    Gebrek,
    GebrekOmschrijving,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    NomicRecord,
    OnbekendGebrek,
    Onderbouw,
    OnderloopsheidschermBeschadigd,
    Rak,
    Rakdeel,
    Scheefstand,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
    ToestandOnderdeel,
    VloerBeschadigd,
)
from tekstherkenning_ark.enums import MateriaalBovenbouw, MateriaalFundering, MateriaalOnderbouw

DEFECT_TYPES = (
    Gebrek,
    BuikInWand,
    GrondVoerendGat,
    LokaalVerdwenenMetselwerk,
    OnbekendGebrek,
    OnderloopsheidschermBeschadigd,
    Scheefstand,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
    VloerBeschadigd,
)


def test_database_models_are_independent_and_keep_explicit_relationships() -> None:
    """Concrete models use separate tables; every defect references its description."""
    configure_mappers()
    for mapper in Base.registry.mappers:
        assert mapper.inherits is None
        assert mapper.polymorphic_identity is None
    for defect_type in DEFECT_TYPES:
        foreign_keys = inspect(defect_type).columns["omschrijving_id"].foreign_keys
        assert {fk.target_fullname for fk in foreign_keys} == {"gebrek_omschrijvingen.id"}
    assert inspect(Rak).relationships["rakdelen"].mapper.class_ is Rakdeel
    assert inspect(Rakdeel).relationships["onderbouw"].mapper.class_ is Onderbouw
    assert "owner_id" not in inspect(GebrekOmschrijving).columns
    assert "owner_id" not in inspect(ToestandOnderdeel).columns


def test_nested_orm_objects_round_trip() -> None:
    """Persist the relationships that remain independent of deferred ownership."""
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    rak = Rak(
        raknaam="R1",
        totale_lengte_m=12.5,
        extra_data={"unknown_source_column": "preserved"},
        nomic_document=[NomicRecord(category="document", data={"document_id": "doc-1"})],
        rakdelen=[
            Rakdeel(
                rakdeel_id="R1-1",
                extracted_info={"bouwjaar": 1999},
                bovenbouw=Bovenbouw(materiaal=MateriaalBovenbouw.METSELWERK),
                onderbouw=Onderbouw(materiaal=MateriaalOnderbouw.HOUT, materiaal_fundering=MateriaalFundering.HOUT),
            )
        ],
    )
    with Session(engine) as session:
        session.add(rak)
        session.commit()
        loaded = session.get(Rak, rak.id, options=(selectinload(Rak.rakdelen), selectinload(Rak.nomic_document)))
        assert loaded is not None
        assert loaded.rakdelen[0].extracted_info == {"bouwjaar": 1999}
        assert loaded.nomic_document[0].data == {"document_id": "doc-1"}
        assert loaded.extra_data == {"unknown_source_column": "preserved"}
    engine.dispose()


@pytest.mark.parametrize("defect_type", DEFECT_TYPES)
def test_classified_defect_references_its_source_description(defect_type: type[Base]) -> None:
    """Each concrete defect persists with a direct description foreign key."""
    assert defect_type.__module__ == "tekstherkenning_ark.db_models.gebrek"
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        description = GebrekOmschrijving(codering="GB1", omschrijving="Schade", figuurnummer="", is_classified=True)
        session.add(description)
        session.flush()
        values = {"omschrijving_id": description.id}
        if defect_type is Gebrek:
            values["kind"] = "Gebrek"
        elif defect_type is OnbekendGebrek:
            values.update(voorstel_gebrek="Onbekend", reden_onbekend="Onbekend")
        defect = defect_type(**values)
        session.add(defect)
        session.commit()
        assert session.get(defect_type, defect.id).omschrijving_id == description.id
    engine.dispose()
