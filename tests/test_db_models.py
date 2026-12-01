from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session, configure_mappers, selectinload

from tekstherkenning_ark.db_models import (
    Base,
    Bovenbouw,
    NomicRecord,
    Onderbouw,
    Rak,
    Rakdeel,
    Scheur,
    ToestandOnderdeel,
)
from tekstherkenning_ark.enums import MateriaalBovenbouw, MateriaalFundering, MateriaalOnderbouw, NietBeschikbaar


def test_all_database_models_register_tables_and_relationships() -> None:
    configure_mappers()

    expected_tables = {
        "rak_base_models",
        "rakken",
        "rakdelen",
        "bovenbouwen",
        "onderbouwen",
        "vloeren",
        "onderloopsheidschermen",
        "palen",
        "kespen",
        "houtmonsters",
        "boorweerstandsmetingen",
        "gebreken",
        "scheuren",
        "scheuren_metselwerk",
        "scheuren_hout",
        "grond_voerende_gaten",
        "buiken_in_wand",
        "scheefstanden",
        "lokaal_verdwenen_metselwerk",
        "onderloopsheidscherm_beschadigd",
        "toestand_onderdelen",
        "onverwachte_resultaten",
        "nomic_records",
    }

    assert expected_tables <= Base.metadata.tables.keys()
    assert inspect(Rak).relationships["rakdelen"].mapper.class_ is Rakdeel
    assert inspect(Rakdeel).relationships["onderbouw"].mapper.class_ is Onderbouw
    assert Rakdeel.__table__.c.rak_id.foreign_keys


def test_nested_orm_objects_round_trip_with_inherited_defect_relationship() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    rak = Rak(
        raknaam="R1",
        totale_lengte_m=12.5,
        nomic_document=[NomicRecord(category="document", data={"document_id": "doc-1"})],
        rakdelen=[
            Rakdeel(
                rakdeel_id="R1-1",
                bovenbouw=Bovenbouw(
                    materiaal=MateriaalBovenbouw.METSELWERK,
                    gebreken=[
                        Scheur(
                            codering="S1",
                            omschrijving="Scheur",
                            figuurnummer=NietBeschikbaar.LEEG,
                        )
                    ],
                    toestand_onderdelen=[
                        ToestandOnderdeel(
                            constructie_onderdeel="bovenbouw",
                            aangetast=NietBeschikbaar.NIET_MEETBAAR,
                        )
                    ],
                ),
                onderbouw=Onderbouw(
                    kespen=[],
                    palen=[],
                    materiaal=MateriaalOnderbouw.HOUT,
                    materiaal_fundering=MateriaalFundering.HOUT,
                ),
            )
        ],
    )

    with Session(engine) as session:
        session.add(rak)
        session.commit()
        loaded_rak = session.scalar(
            select(Rak).options(
                selectinload(Rak.rakdelen).selectinload(Rakdeel.bovenbouw).selectinload(Bovenbouw.gebreken),
                selectinload(Rak.rakdelen).selectinload(Rakdeel.bovenbouw).selectinload(Bovenbouw.toestand_onderdelen),
                selectinload(Rak.nomic_document),
            )
        )

    assert loaded_rak is not None
    loaded_defect = loaded_rak.rakdelen[0].bovenbouw.gebreken[0]
    assert isinstance(loaded_defect, Scheur)
    assert loaded_defect.codering == "S1"
    loaded_bovenbouw = loaded_rak.rakdelen[0].bovenbouw
    assert loaded_bovenbouw.toestand_onderdelen[0].aangetast == NietBeschikbaar.NIET_MEETBAAR.value
    assert loaded_rak.nomic_document[0].data == {"document_id": "doc-1"}
