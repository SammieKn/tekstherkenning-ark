"""Persistence helpers for the flat Pydantic rak model."""

import json
from enum import Enum
from typing import TYPE_CHECKING, Any, TypeVar

from pydantic import BaseModel, JsonValue, TypeAdapter
from sqlalchemy import Text, inspect, select
from sqlalchemy.orm import Session

from tekstherkenning_ark import db_models, models_new
from tekstherkenning_ark.db import Database
from tekstherkenning_ark.enums import NietBeschikbaar
from tekstherkenning_ark.models_new.onverwacht_resultaat import OnverwachtResultaat

if TYPE_CHECKING:
    from tekstherkenning_ark.models_new.rak import Rak

TRak = TypeVar("TRak", bound="Rak")
TDatabaseModel = TypeVar("TDatabaseModel", bound=db_models.Base)

_JSON = TypeAdapter(JsonValue)

_COLLECTIONS: tuple[tuple[str, type[BaseModel], type[db_models.Base]], ...] = (
    ("bovenbouwen", models_new.Bovenbouw, db_models.Bovenbouw),
    ("onderbouwen", models_new.Onderbouw, db_models.Onderbouw),
    ("vloeren", models_new.Vloer, db_models.Vloer),
    ("onderloopsheidschermen", models_new.Onderloopsheidscherm, db_models.Onderloopsheidscherm),
    ("palen", models_new.Paal, db_models.Paal),
    ("kespen", models_new.Kesp, db_models.Kesp),
    ("houtmonsters", models_new.Houtmonster, db_models.Houtmonster),
    ("boorweerstandsmetingen", models_new.Boorweerstandsmeting, db_models.Boorweerstandsmeting),
    ("toestand_onderdelen", models_new.ToestandOnderdeel, db_models.ToestandOnderdeel),
)

_DEFECTS: tuple[tuple[type[BaseModel], type[db_models.Base]], ...] = (
    (models_new.Scheur, db_models.Scheur),
    (models_new.ScheurMetselwerk, db_models.ScheurMetselwerk),
    (models_new.ScheurHout, db_models.ScheurHout),
    (models_new.GrondVoerendGat, db_models.GrondVoerendGat),
    (models_new.BuikInWand, db_models.BuikInWand),
    (models_new.Scheefstand, db_models.Scheefstand),
    (models_new.LokaalVerdwenenMetselwerk, db_models.LokaalVerdwenenMetselwerk),
    (models_new.OnderloopsheidschermBeschadigd, db_models.OnderloopsheidschermBeschadigd),
    (models_new.VloerBeschadigd, db_models.VloerBeschadigd),
    (models_new.OnbekendGebrek, db_models.OnbekendGebrek),
)


def _json_value(value: Any) -> Any:
    """Validate values that must survive storage as JSON.

    Parameters
    ----------
    value : Any
        Value to validate.

    Returns
    -------
    Any
        The validated JSON-compatible value.
    """
    validated = _JSON.validate_python(value, strict=True)
    json.dumps(validated, allow_nan=False)
    return validated


def _save_error(
    session: Session,
    error: OnverwachtResultaat,
    raknaam: str,
    *,
    table_name: str | None = None,
    row_id: int | None = None,
    column_name: str | None = None,
    is_listed: bool = False,
) -> None:
    """Store an error and, when available, the field it belongs to.

    Parameters
    ----------
    session : Session
        Active database transaction.
    error : OnverwachtResultaat
        Error to store.
    raknaam : str
        Owning rak.
    table_name : str | None
        Table containing the affected field.
    row_id : int | None
        Integer primary key for a non-rak row.
    column_name : str | None
        Affected field.
    is_listed : bool
        Whether the error is in the rak's standalone list.
    """
    if error.rak_id != raknaam:
        raise ValueError(f"Unexpected result has conflicting rak_id {error.rak_id!r}")
    session.add(
        db_models.OnverwachtResultaat(
            rak_id=error.rak_id,
            rakdeel_name=error.rakdeel_name,
            waarde=_json_value(error.waarde),
            onverwacht_resultaat_type=error.onverwacht_resultaat_type.value,
            details=error.details,
            model_pad=error.model_pad,
            extra_data=_json_value(error.model_extra or {}),
            table_name=table_name,
            row_id=row_id,
            rak_row_id=raknaam if table_name == "rakken" else None,
            column_name=column_name,
            is_listed=is_listed,
        )
    )


def _save_row(
    session: Session,
    model: BaseModel,
    db_type: type[TDatabaseModel],
    raknaam: str,
    **additional: Any,
) -> TDatabaseModel:
    """Write scalar fields and their separately stored errors.

    Parameters
    ----------
    session : Session
        Active database transaction.
    model : BaseModel
        Pydantic source object.
    db_type : type[TDatabaseModel]
        SQLAlchemy model for the source object.
    raknaam : str
        Owning rak.
    **additional : Any
        Database-only fields.

    Returns
    -------
    TDatabaseModel
        The inserted database row.
    """
    model_rak_id = getattr(model, "rak_id", raknaam)
    if model_rak_id != raknaam:
        raise ValueError(f"{type(model).__name__} has conflicting rak_id {model_rak_id!r}")
    columns = inspect(db_type).columns
    values: dict[str, Any] = {"extra_data": _json_value(model.model_extra or {}), **additional}
    errors: list[tuple[str, OnverwachtResultaat]] = []
    for name in type(model).model_fields:
        if name not in columns:
            continue
        value = getattr(model, name)
        if isinstance(value, OnverwachtResultaat):
            errors.append((name, value))
            value = "ERR"
        elif isinstance(value, Enum):
            value = value.value
        if value is not None and isinstance(columns[name].type, Text):
            value = str(value)
        values[name] = value
    row = db_type(**values)
    session.add(row)
    session.flush()
    identity = inspect(row).identity
    if identity is None:
        raise RuntimeError(f"No primary key was assigned to {db_type.__name__}")
    table_name = inspect(db_type).local_table.name
    for name, error in errors:
        row_id = None if isinstance(row, db_models.Rak) else identity[0]
        if row_id is not None and not isinstance(row_id, int):
            raise TypeError(f"Expected an integer primary key for {table_name}")
        _save_error(
            session,
            error,
            raknaam,
            table_name=table_name,
            row_id=row_id,
            column_name=name,
        )
    return row


def write_rak(rak: "Rak", database: Database) -> None:
    """Write a new rak and all its records in one transaction.

    Parameters
    ----------
    rak : Rak
        Rak to store.
    database : Database
        Database to write to.
    """
    if not isinstance(rak.raknaam, str) or not rak.raknaam.strip():
        raise ValueError("A rak must have a nonempty string raknaam to be stored")
    raknaam = rak.raknaam
    with database.session_factory.begin() as session:
        if session.get(db_models.Rak, raknaam) is not None:
            raise ValueError(f"Rak {raknaam!r} already exists in the database")
        _save_row(session, rak, db_models.Rak, raknaam)
        descriptions: dict[int, int] = {}
        for description in rak.gebreksomschrijvingen:
            row = _save_row(session, description, db_models.GebrekOmschrijving, raknaam, is_listed=True)
            descriptions[id(description)] = row.id
        rakdelen: dict[int, int] = {}
        for rakdeel in rak.rakdelen:
            if id(rakdeel) in rakdelen:
                raise ValueError("A rakdeel cannot appear more than once in the rakdelen collection")
            row = _save_row(session, rakdeel, db_models.Rakdeel, raknaam)
            rakdelen[id(rakdeel)] = row.id
        for info in rak.rakdeel_infos:
            info.validate_rakdeel()
            source_id = rakdelen.get(id(info.rakdeel))
            if source_id is None:
                raise ValueError(f"RakdeelInfo references an unknown rakdeel_name {info.rakdeel_name!r}")
            _save_row(session, info, db_models.RakdeelInfo, raknaam, rakdeel_id=source_id)
        for name, _, db_type in _COLLECTIONS:
            for record in getattr(rak, name):
                _save_row(session, record, db_type, raknaam)
        defect_types = dict(_DEFECTS)
        for position, defect in enumerate(rak.gebreken):
            db_type = defect_types[type(defect)]
            description_id = None
            if defect.gebreksomschrijving is not None:
                description = defect.gebreksomschrijving
                description_id = descriptions.get(id(description))
                if description_id is None:
                    row = _save_row(session, description, db_models.GebrekOmschrijving, raknaam, is_listed=False)
                    description_id = row.id
                    descriptions[id(description)] = description_id
            _save_row(
                session,
                defect,
                db_type,
                raknaam,
                gebreksomschrijving_id=description_id,
                volgorde=position,
            )
        for error in rak.onverwachte_resultaten:
            _save_error(session, error, raknaam, is_listed=True)


def _error_model(row: db_models.OnverwachtResultaat) -> OnverwachtResultaat:
    """Reconstruct an error from its stored fields.

    Parameters
    ----------
    row : db_models.OnverwachtResultaat
        Stored error.

    Returns
    -------
    OnverwachtResultaat
        Reconstructed error.
    """
    return OnverwachtResultaat.model_validate(
        {
            "rak_id": row.rak_id,
            "rakdeel_name": row.rakdeel_name,
            "waarde": row.waarde,
            "onverwacht_resultaat_type": row.onverwacht_resultaat_type,
            "details": row.details,
            "model_pad": row.model_pad,
            **(row.extra_data or {}),
        }
    )


def _load_row(
    row: db_models.Base,
    model_type: type[BaseModel],
    errors: dict[tuple[str, int | str, str], OnverwachtResultaat],
    **additional: Any,
) -> BaseModel:
    """Reconstruct a model from its scalar columns and referenced errors.

    Parameters
    ----------
    row : db_models.Base
        Stored database row.
    model_type : type[BaseModel]
        Pydantic type to restore.
    errors : dict
        Errors indexed by table, primary key and field.
    **additional : Any
        Reconstructed non-scalar fields.

    Returns
    -------
    BaseModel
        Reconstructed object.
    """
    mapper = inspect(type(row))
    columns = mapper.columns
    identity = inspect(row).identity
    if identity is None:
        raise RuntimeError(f"No primary key was found for {mapper.local_table.name}")
    key = identity[0]
    values = dict(getattr(row, "extra_data") or {})
    for name in model_type.model_fields:
        if name in columns:
            values[name] = errors.pop((mapper.local_table.name, key, name), getattr(row, name))
    values.update(additional)
    return model_type.model_validate(values)


def read_rak(raknaam: str, database: Database, rak_type: type[TRak]) -> TRak:
    """Read a rak and all of its stored records.

    Parameters
    ----------
    raknaam : str
        Primary key of the rak.
    database : Database
        Database to read from.
    rak_type : type[TRak]
        Pydantic rak type to reconstruct.

    Returns
    -------
    TRak
        Reconstructed rak.
    """
    with database.get_session() as session:
        return _read_rak(session, raknaam, rak_type)


def _read_rak(session: Session, raknaam: str, rak_type: type[TRak]) -> TRak:
    """Reconstruct a rak using an existing session."""
    rak_row = session.get(db_models.Rak, raknaam)
    if rak_row is None:
        raise LookupError(f"Rak {raknaam!r} was not found in the database")
    error_rows = list(
        session.scalars(
            select(db_models.OnverwachtResultaat)
            .where(db_models.OnverwachtResultaat.rak_id == raknaam)
            .order_by(db_models.OnverwachtResultaat.id)
        )
    )
    errors: dict[tuple[str, int | str, str], OnverwachtResultaat] = {}
    listed_errors = []
    for row in error_rows:
        error = _error_model(row)
        if row.table_name is None and not row.is_listed:
            raise ValueError(f"Unexpected result {row.id} has no location and is not in the rak list")
        if row.table_name == "rakken" and row.rak_row_id != raknaam:
            raise ValueError(f"Unexpected result {row.id} references another rak")
        if row.is_listed:
            listed_errors.append(error)
        if row.table_name is not None:
            key = row.rak_row_id if row.table_name == "rakken" else row.row_id
            if key is None or row.column_name is None:
                raise ValueError(f"Unexpected result {row.id} has an incomplete location")
            location = (row.table_name, key, row.column_name)
            if location in errors:
                raise ValueError(f"Multiple unexpected results reference {location}")
            errors[location] = error

    rak = _load_row(rak_row, rak_type, errors)
    descriptions: dict[int, models_new.GebrekOmschrijving] = {}
    listed_descriptions = []
    for row in session.scalars(
        select(db_models.GebrekOmschrijving)
        .where(db_models.GebrekOmschrijving.rak_id == raknaam)
        .order_by(db_models.GebrekOmschrijving.id)
    ):
        description = models_new.GebrekOmschrijving.model_validate(
            _load_row(row, models_new.GebrekOmschrijving, errors)
        )
        descriptions[row.id] = description
        if row.is_listed:
            listed_descriptions.append(description)
    setattr(rak, "gebreksomschrijvingen", listed_descriptions)

    rakdelen: dict[int, models_new.Rakdeel] = {}
    for row in session.scalars(
        select(db_models.Rakdeel).where(db_models.Rakdeel.rak_id == raknaam).order_by(db_models.Rakdeel.id)
    ):
        rakdelen[row.id] = models_new.Rakdeel.model_validate(_load_row(row, models_new.Rakdeel, errors))
    setattr(rak, "rakdelen", list(rakdelen.values()))
    infos = []
    for row in session.scalars(
        select(db_models.RakdeelInfo).where(db_models.RakdeelInfo.rak_id == raknaam).order_by(db_models.RakdeelInfo.id)
    ):
        source = rakdelen.get(row.rakdeel_id)
        if source is None:
            raise ValueError(f"RakdeelInfo references a rakdeel outside rak {raknaam!r}")
        infos.append(_load_row(row, models_new.RakdeelInfo, errors, rakdeel=source))
    setattr(rak, "rakdeel_infos", infos)

    for name, model_type, db_type in _COLLECTIONS:
        columns = inspect(db_type).columns
        rows = session.scalars(select(db_type).where(columns["rak_id"] == raknaam).order_by(columns["id"]))
        setattr(rak, name, [_load_row(row, model_type, errors) for row in rows])

    defects = []
    for model_type, db_type in _DEFECTS:
        columns = inspect(db_type).columns
        rows = session.scalars(select(db_type).where(columns["rak_id"] == raknaam))
        for row in rows:
            description = None
            description_id = getattr(row, "gebreksomschrijving_id")
            if description_id is not None:
                if description_id not in descriptions:
                    raise ValueError(f"Defect references a description outside rak {raknaam!r}")
                description = descriptions[description_id]
            defects.append(
                (getattr(row, "volgorde"), _load_row(row, model_type, errors, gebreksomschrijving=description))
            )
    defects.sort(key=lambda item: item[0])
    setattr(rak, "gebreken", [defect for _, defect in defects])
    setattr(rak, "onverwachte_resultaten", listed_errors)
    if errors:
        raise ValueError(f"Unexpected results reference missing fields or rows: {list(errors)}")
    return rak_type.model_validate(rak)


def backfill_structural_components(raknaam: str, database: Database, rak_type: type[TRak]) -> None:
    """Persist only missing structural records and unset classified fields in one transaction.

    Parameters
    ----------
    raknaam : str
        Identifier of the existing rak.
    database : Database
        Database containing the rak.
    rak_type : type[TRak]
        Pydantic rak class used to reconstruct and generate records.
    """
    collections = (
        ("rakdelen", db_models.Rakdeel, ("bouwjaar", "lengte_m_omschrijving")),
        ("bovenbouwen", db_models.Bovenbouw, ("materiaal", "bovenkant_deksteen_cm_tov_nap")),
        ("onderbouwen", db_models.Onderbouw, ("materiaal", "materiaal_fundering")),
        ("vloeren", db_models.Vloer, ("materiaal", "bovenkant_vloer_cm_tov_nap")),
        ("onderloopsheidschermen", db_models.Onderloopsheidscherm, ()),
    )
    with database.session_factory.begin() as session:
        if database.engine.dialect.name == "sqlite":
            # SQLite ignores FOR UPDATE, so lock before reading the records to backfill.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        if session.get(db_models.Rak, raknaam, with_for_update=True) is None:
            raise LookupError(f"Rak {raknaam!r} was not found in the database")
        rak = _read_rak(session, raknaam, rak_type)
        rak.generate_structural_components()
        for collection_name, db_type, fields in collections:
            columns = inspect(db_type).columns
            existing = {}
            for row in session.scalars(select(db_type).where(columns["rak_id"] == raknaam).with_for_update()):
                if row.rakdeel_name is None:
                    continue
                if row.rakdeel_name in existing:
                    raise ValueError(f"Multiple {collection_name} records found for rakdeel_name {row.rakdeel_name!r}")
                existing[row.rakdeel_name] = row
            for record in getattr(rak, collection_name):
                identifier = record.rakdeel_name
                if identifier is None:
                    continue
                row = existing.get(identifier)
                if row is None:
                    if collection_name == "rakdelen":
                        raise ValueError(f"Rakdeel {identifier!r} disappeared during backfill")
                    _save_row(session, record, db_type, raknaam)
                    continue
                for field in fields:
                    value = getattr(record, field)
                    if (
                        getattr(row, field) in (None, "")
                        and value is not None
                        and value is not NietBeschikbaar.LEEG
                        and not isinstance(value, OnverwachtResultaat)
                    ):
                        setattr(row, field, str(value.value if isinstance(value, Enum) else value))
