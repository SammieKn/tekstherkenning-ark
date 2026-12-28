from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from alembic.autogenerate.api import AutogenContext
from sqlalchemy.engine import Connection

from tekstherkenning_ark.db import database
from tekstherkenning_ark.db_models import Base
from tekstherkenning_ark.db_models.base import JSONValue, PydanticJSONValue

config = context.config
target_metadata = Base.metadata

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def run_migrations(connection: Connection) -> None:
    """Run migrations on the supplied connection."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        render_item=render_item,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_offline() -> None:
    """Generate migration SQL without opening a database connection."""
    context.configure(
        url=database.engine.url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_item=render_item,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations using the configured engine or supplied connection."""
    connection = config.attributes.get("connection")
    if connection is not None:
        run_migrations(connection)
    else:
        with database.engine.connect() as engine_connection:
            run_migrations(engine_connection)


def render_item(type_: str, obj: object, autogen_context: AutogenContext) -> str | bool:
    """Render application JSON decorators as portable SQLAlchemy JSON types."""
    if type_ == "type" and isinstance(obj, (JSONValue, PydanticJSONValue)):
        return "sa.JSON()"
    return False


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
