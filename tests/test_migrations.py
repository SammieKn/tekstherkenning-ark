from pathlib import Path

from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect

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

    database.upgrade_database()
    with database.engine.connect() as connection:
        assert MigrationContext.configure(connection).get_current_revision() == revision
    database.engine.dispose()
