from sqlalchemy import create_engine, inspect, select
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
    RakBaseModel,
    Rakdeel,
    Scheefstand,
    Scheur,
    ScheurHout,
    ScheurMetselwerk,
    ToestandOnderdeel,
    VloerBeschadigd,
)
from tekstherkenning_ark.enums import MateriaalBovenbouw, MateriaalFundering, MateriaalOnderbouw, NietBeschikbaar
from tekstherkenning_ark.models.rakdeel_info import RakdeelInfo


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
        "gebrek_omschrijvingen",
        "onbekende_gebreken",
        "vloer_beschadigd",
    }

    assert expected_tables <= Base.metadata.tables.keys()
    assert inspect(Rak).relationships["rakdelen"].mapper.class_ is Rakdeel
    assert inspect(Rakdeel).relationships["onderbouw"].mapper.class_ is Onderbouw
    assert Rakdeel.__table__.c.rak_id.foreign_keys
    assert inspect(RakBaseModel).relationships["gebreksomschrijvingen"].mapper.class_ is GebrekOmschrijving
    assert inspect(GebrekOmschrijving).relationships["_extracted_gebreken"].mapper.class_ is Gebrek
    defect_types = (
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
    assert all(inspect(defect_type).polymorphic_identity == defect_type.__name__ for defect_type in defect_types)


def test_nested_orm_objects_round_trip_with_classified_defect_description() -> None:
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
                extracted_info=RakdeelInfo(bouwjaar=1999),
                bovenbouw=Bovenbouw(
                    materiaal=MateriaalBovenbouw.METSELWERK,
                    gebreksomschrijvingen=[
                        GebrekOmschrijving(
                            codering="S1",
                            omschrijving="Scheur",
                            figuurnummer=NietBeschikbaar.LEEG,
                            extracted_gebreken=[
                                Scheur(
                                    start_object_id="P1.1",
                                    eind_object_id="P1.2",
                                )
                            ],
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
                selectinload(Rak.rakdelen)
                .selectinload(Rakdeel.bovenbouw)
                .selectinload(Bovenbouw.gebreksomschrijvingen)
                .selectinload(GebrekOmschrijving._extracted_gebreken),
                selectinload(Rak.rakdelen).selectinload(Rakdeel.bovenbouw).selectinload(Bovenbouw.toestand_onderdelen),
                selectinload(Rak.nomic_document),
            )
        )
        assert loaded_rak is not None
        loaded_defect = loaded_rak.rakdelen[0].bovenbouw.gebreken[0]
        assert isinstance(loaded_defect, Scheur)
        assert loaded_defect.kind == "Scheur"
        assert loaded_defect.start_object_id == "P1.1"
        assert loaded_defect.omschrijving.codering == "S1"
        loaded_bovenbouw = loaded_rak.rakdelen[0].bovenbouw
        assert loaded_bovenbouw.toestand_onderdelen[0].aangetast == NietBeschikbaar.NIET_MEETBAAR.value
        assert loaded_rak.nomic_document[0].data == {"document_id": "doc-1"}
        assert loaded_rak.extra_data == {"unknown_source_column": "preserved"}
        assert loaded_rak.rakdelen[0].extracted_info == RakdeelInfo(bouwjaar=1999)


def test_unclassified_defect_description_round_trips_as_unclassified() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    rak = Rak(
        raknaam="R1",
        totale_lengte_m=12.5,
        rakdelen=[
            Rakdeel(
                rakdeel_id="R1-1",
                bovenbouw=Bovenbouw(
                    materiaal=MateriaalBovenbouw.METSELWERK,
                    gebreksomschrijvingen=[
                        GebrekOmschrijving(
                            codering="G1",
                            omschrijving="Nog niet geclassificeerd",
                            figuurnummer=NietBeschikbaar.LEEG,
                            extra_data={"model_pad": "bovenbouw"},
                        ),
                        GebrekOmschrijving(
                            codering="G2",
                            omschrijving="Geclassificeerd zonder gebreken",
                            figuurnummer=NietBeschikbaar.LEEG,
                            extracted_gebreken=[],
                        ),
                    ],
                ),
            )
        ],
    )

    with Session(engine) as session:
        session.add(rak)
        session.commit()
        loaded_rakdeel = session.scalar(
            select(Rakdeel).options(
                selectinload(Rakdeel.bovenbouw)
                .selectinload(Bovenbouw.gebreksomschrijvingen)
                .selectinload(GebrekOmschrijving._extracted_gebreken)
            )
        )

    assert loaded_rakdeel is not None
    loaded_bovenbouw = loaded_rakdeel.bovenbouw
    descriptions = {item.codering: item for item in loaded_bovenbouw.gebreksomschrijvingen}
    assert descriptions["G1"].extracted_gebreken is None
    assert descriptions["G1"].extra_data == {"model_pad": "bovenbouw"}
    assert descriptions["G2"].extracted_gebreken == []
    try:
        loaded_bovenbouw.gebreken
    except ValueError as error:
        assert "has not been classified yet" in str(error)
    else:
        raise AssertionError("Unclassified defect descriptions must not expose a classified defect list.")
