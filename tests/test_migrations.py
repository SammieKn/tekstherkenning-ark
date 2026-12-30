from pathlib import Path

import pytest
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, text

from tekstherkenning_ark.db import Database, DatabaseSettings
from tekstherkenning_ark.db_models import Base


def test_database_upgrade_applies_alembic_revision_and_is_repeatable(tmp_path: Path) -> None:
    database = Database(DatabaseSettings(use_local_db=True, local_db_file=tmp_path / "migrations.sqlite3"))

    database.create_tables()
    table_names = set(inspect(database.engine).get_table_names())
    with database.engine.connect() as connection:
        revision = MigrationContext.configure(connection).get_current_revision()

    assert set(Base.metadata.tables) <= table_names
    assert "alembic_version" in table_names
    assert revision is not None
    inspector = inspect(database.engine)
    for table in Base.metadata.sorted_tables:
        assert {column.name for column in table.columns} == {
            column["name"] for column in inspector.get_columns(table.name)
        }

    database.upgrade_database()
    with database.engine.connect() as connection:
        assert MigrationContext.configure(connection).get_current_revision() == revision
    database.engine.dispose()


def test_flat_schema_migration_refuses_to_delete_existing_data(tmp_path: Path) -> None:
    """Existing records require an explicit backup and database recreation."""
    database = Database(DatabaseSettings(use_local_db=True, local_db_file=tmp_path / "existing.sqlite3"))
    database.upgrade_database("32f2f4ca7032")
    with database.engine.begin() as connection:
        connection.execute(
            text("INSERT INTO rak_base_models (id, model_type, opmerkingen, extra_data) VALUES (1, 'rak', '', '{}')")
        )

    with pytest.raises(RuntimeError, match="contains data"):
        database.upgrade_database()

    with database.engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM rak_base_models")) == 1
        assert MigrationContext.configure(connection).get_current_revision() == "32f2f4ca7032"
    database.engine.dispose()
