from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

import tekstherkenning_ark.db as db_module
from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import Base, Rak, Rakdeel, RakdeelInfo


def test_local_sqlite_settings_resolve_paths(tmp_path: Path) -> None:
    settings = DatabaseSettings(local_db_file=tmp_path / "nested" / "local # 100%.sqlite")
    url = settings.connection_url

    assert settings.use_local_db is True
    assert url.drivername == "sqlite"
    assert url.database == str(settings.local_db_file)


def test_external_postgresql_settings_encode_credentials_and_require_ssl() -> None:
    settings = DatabaseSettings(
        use_local_db=False,
        db_server_name="postgres.example.invalid",
        db_name="ark",
        db_user="test-user",
        db_password="safe:/password",
        db_port=5433,
    )
    url = make_url(settings.connection_url.render_as_string(hide_password=False))

    assert url.drivername == "postgresql+psycopg2"
    assert url.username == "test-user"
    assert url.password == "safe:/password"
    assert url.port == 5433
    assert url.query["sslmode"] == "require"
    assert "safe:/password" not in repr(settings)


def test_external_database_url_uses_postgresql_driver_by_default() -> None:
    settings = DatabaseSettings(
        use_local_db=False,
        database_url="postgresql://test-user:test-password@postgres.example.invalid/ark",
    )

    assert settings.connection_url.drivername == "postgresql+psycopg2"


def test_database_creates_sqlite_tables_and_reads_written_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database_file = tmp_path / "nested" / "ark.sqlite"
    settings = DatabaseSettings(local_db_file=database_file)
    database = Database(settings)
    monkeypatch.setattr(db_module, "database", database)
    Base.metadata.create_all(database.engine)

    saved_rak = db_module.write_model(
        Rak(
            raknaam="R1",
            totale_lengte_m="12.5",
        )
    )

    assert database_file.is_file()
    loaded_rak = db_module.read_model(Rak, saved_rak.raknaam)
    assert loaded_rak is not None
    assert loaded_rak.raknaam == "R1"
    assert loaded_rak.totale_lengte_m == "12.5"
    assert len(db_module.read_models(Rak)) == 1

    source = db_module.write_model(Rakdeel(rak_id=saved_rak.raknaam, rakdeel_name="A"))
    saved_info = db_module.write_model(RakdeelInfo(rak_id=saved_rak.raknaam, rakdeel_id=source.id))
    loaded_info = db_module.read_model(RakdeelInfo, saved_info.id)
    assert loaded_info is not None
    assert loaded_info.rak_id == "R1"

    with db_module.get_session() as session:
        assert session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
