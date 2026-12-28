from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import selectinload

import tekstherkenning_ark.db as db_module
from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import NomicRecord, Rak


def test_local_sqlite_settings_resolve_relative_paths_from_working_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    settings = DatabaseSettings.from_environment(
        {
            "USE_LOCAL_DB": "true",
            "LOCAL_DB_FILE": r"nested\local # 100%.sqlite",
        }
    )
    url = settings.connection_url

    assert settings.use_local_db is True
    assert settings.local_db_file == tmp_path / "nested" / "local # 100%.sqlite"
    assert url.drivername == "sqlite"
    assert url.database == str(settings.local_db_file)


def test_external_postgresql_settings_encode_credentials_and_require_ssl() -> None:
    settings = DatabaseSettings.from_environment(
        {
            "USE_LOCAL_DB": "false",
            "DB_SERVER_NAME": "postgres.example.invalid",
            "DB_NAME": "ark",
            "DB_USER": "test-user",
            "DB_PASSWORD": "safe:/password",
            "DB_PORT": "5433",
        }
    )
    url = make_url(settings.connection_url.render_as_string(hide_password=False))

    assert url.drivername == "postgresql+psycopg2"
    assert url.username == "test-user"
    assert url.password == "safe:/password"
    assert url.port == 5433
    assert url.query["sslmode"] == "require"
    assert "safe:/password" not in repr(settings)


def test_external_database_url_uses_postgresql_driver_by_default() -> None:
    settings = DatabaseSettings.from_environment(
        {
            "USE_LOCAL_DB": "false",
            "DATABASE_URL": "postgresql://test-user:test-password@postgres.example.invalid/ark",
        }
    )

    assert settings.connection_url.drivername == "postgresql+psycopg2"


def test_database_creates_sqlite_tables_and_reads_written_models(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database_file = tmp_path / "nested" / "ark.sqlite"
    settings = DatabaseSettings(local_db_file=database_file)
    database = Database(settings)
    monkeypatch.setattr(db_module, "database", database)
    db_module.create_tables()

    saved_rak = db_module.write_model(
        Rak(
            raknaam="R1",
            totale_lengte_m=12.5,
            nomic_document=[NomicRecord(category="document", data={"document_id": "doc-1"})],
        )
    )

    assert database_file.is_file()
    assert saved_rak.id is not None
    loaded_rak = db_module.read_model(Rak, saved_rak.id, options=(selectinload(Rak.nomic_document),))
    assert loaded_rak is not None
    assert loaded_rak.raknaam == "R1"
    assert loaded_rak.nomic_document[0].data == {"document_id": "doc-1"}
    assert len(db_module.read_models(Rak)) == 1

    with db_module.get_session() as session:
        assert session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
