from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.util import CommandError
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
    with database.engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []
    assert {item["name"] for item in inspector.get_check_constraints("onverwachte_resultaten")} == {
        "ck_onverwacht_resultaat_location"
    }

    database.upgrade_database()
    with database.engine.connect() as connection:
        assert MigrationContext.configure(connection).get_current_revision() == revision

    config = Config()
    migration_path = Path(__file__).parent.parent / "src" / "tekstherkenning_ark" / "migrations"
    config.set_main_option("script_location", str(migration_path).replace("%", "%%"))
    with database.engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
    assert not (set(inspect(database.engine).get_table_names()) & set(Base.metadata.tables))
    database.upgrade_database()
    with database.engine.connect() as connection:
        assert MigrationContext.configure(connection).get_current_revision() == revision
    database.engine.dispose()


def test_reset_migration_does_not_replace_an_old_database(tmp_path: Path) -> None:
    """The new history cannot silently overwrite a database on an old revision."""
    database = Database(DatabaseSettings(use_local_db=True, local_db_file=tmp_path / "existing.sqlite3"))
    with database.engine.begin() as connection:
        connection.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)"))
        connection.execute(text("INSERT INTO alembic_version (version_num) VALUES ('32f2f4ca7032')"))
        connection.execute(text("CREATE TABLE existing_records (id INTEGER PRIMARY KEY)"))
        connection.execute(text("INSERT INTO existing_records (id) VALUES (1)"))

    with pytest.raises(CommandError, match="32f2f4ca7032"):
        database.upgrade_database()

    with database.engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM existing_records")) == 1
        assert MigrationContext.configure(connection).get_current_revision() == "32f2f4ca7032"
    database.engine.dispose()
