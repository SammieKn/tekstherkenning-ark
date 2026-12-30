from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TypeVar

from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import URL, Dialect, Engine, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.orm.interfaces import ORMOption

from tekstherkenning_ark import constants
from tekstherkenning_ark.db_models import Base


@dataclass(frozen=True)
class DatabaseSettings:
    """Connection settings for local SQLite or an external SQLAlchemy database."""

    use_local_db: bool = constants.USE_LOCAL_DB
    local_db_file: Path = constants.LOCAL_DB_FILE
    database_url: str | None = field(default=constants.DATABASE_URL, repr=False)
    db_server_name: str | None = constants.DB_SERVER_NAME
    db_name: str | None = constants.DB_NAME
    db_user: str | None = constants.DB_USER
    db_password: str | None = field(default=constants.DB_PASSWORD, repr=False)
    db_port: int = constants.DB_PORT
    echo: bool = constants.ECHO

    def __post_init__(self) -> None:
        """Validate the selected backend's required settings."""
        if self.use_local_db:
            local_db_file = self.local_db_file.expanduser().resolve()
            if local_db_file.is_dir():
                raise ValueError("LOCAL_DB_FILE must point to a SQLite file, not a directory.")
            object.__setattr__(self, "local_db_file", local_db_file)
        elif self.database_url is None and not all((self.db_server_name, self.db_name, self.db_user)):
            raise ValueError("Set DATABASE_URL or DB_SERVER_NAME, DB_NAME, and DB_USER when USE_LOCAL_DB is false.")

    @property
    def connection_url(self) -> URL:
        """Build a SQLAlchemy URL without exposing credentials in string formatting."""
        if self.use_local_db:
            return URL.create("sqlite", database=str(self.local_db_file))

        if self.database_url is not None:
            url = make_url(self.database_url)
            if url.drivername in {"postgres", "postgresql"}:
                return url.set(drivername="postgresql+psycopg2")
            return url

        if not all((self.db_server_name, self.db_name, self.db_user)):
            raise ValueError("Set DB_SERVER_NAME, DB_NAME, and DB_USER when DATABASE_URL is empty.")
        return URL.create(
            "postgresql+psycopg2",
            username=self.db_user,
            password=self.db_password,
            host=self.db_server_name,
            port=self.db_port,
            database=self.db_name,
            query={"sslmode": "require"},
        )


ModelT = TypeVar("ModelT", bound=Base)


class Database:
    """Create database connections and read/write SQLAlchemy models."""

    def __init__(self, settings: DatabaseSettings) -> None:
        self.settings = settings
        if settings.use_local_db:
            settings.local_db_file.parent.mkdir(parents=True, exist_ok=True)

        connect_args = {"check_same_thread": False} if settings.use_local_db else {}
        self.engine: Engine = create_engine(
            settings.connection_url,
            echo=settings.echo,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        self.session_factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)

        if settings.use_local_db:
            self._enable_sqlite_foreign_keys()
        elif settings.database_url is None and settings.db_password is None:
            self._enable_azure_postgresql_auth()

    def _enable_sqlite_foreign_keys(self) -> None:
        """Enable SQLite foreign-key enforcement for each new connection."""

        @event.listens_for(self.engine, "connect")
        def set_foreign_keys(dbapi_connection: Any, connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA foreign_keys=ON")
            finally:
                cursor.close()

    def _enable_azure_postgresql_auth(self) -> None:
        """Use an Azure access token for passwordless PostgreSQL connections."""
        credential: Any = None

        @event.listens_for(self.engine, "do_connect")
        def provide_token(
            dialect: Dialect,
            connection_record: Any,
            cargs: tuple[Any, ...],
            cparams: dict[str, Any],
        ) -> None:
            nonlocal credential
            if dialect.name != "postgresql":
                return

            if credential is None:
                from azure.identity import DefaultAzureCredential

                credential = DefaultAzureCredential()
            access_token = credential.get_token("https://ossrdbms-aad.database.windows.net/.default")
            cparams["password"] = access_token.token

    def create_tables(self) -> None:
        """Apply database migrations through the latest revision."""
        self.upgrade_database()

    def upgrade_database(self, revision: str = "head") -> None:
        """Upgrade this database to the requested Alembic revision.

        Parameters
        ----------
        revision : str, default="head"
            Alembic revision identifier to upgrade to.
        """
        from alembic.command import upgrade
        from alembic.config import Config

        config = Config()
        migration_path = Path(__file__).parent / "migrations"
        config.set_main_option("script_location", str(migration_path).replace("%", "%%"))
        with self.engine.begin() as connection:
            config.attributes["connection"] = connection
            upgrade(config, revision)

    @contextmanager
    def get_session(self) -> Iterator[Session]:
        """Yield a session; callers are responsible for committing writes."""
        with self.session_factory() as session:
            yield session

    def write_model(self, model: ModelT) -> ModelT:
        """Insert or update a model and return its persistent instance."""
        with self.session_factory.begin() as session:
            persisted_model = session.merge(model)
            session.flush()
            return persisted_model

    def read_model(
        self,
        model_type: type[ModelT],
        primary_key: int | str,
        options: Sequence[ORMOption] = (),
    ) -> ModelT | None:
        """Read a model by primary key.

        Parameters
        ----------
        model_type : type[ModelT]
            SQLAlchemy model class to query.
        primary_key : int | str
            Primary-key value.
        options : Sequence[ORMOption], default=()
            Optional SQLAlchemy loader options for nested relationships.
        """
        with self.session_factory() as session:
            return session.get(model_type, primary_key, options=options)

    def read_models(
        self,
        model_type: type[ModelT],
        options: Sequence[ORMOption] = (),
    ) -> list[ModelT]:
        """Read all instances of a model type."""
        with self.session_factory() as session:
            statement = select(model_type).options(*options)
            return list(session.scalars(statement).all())


db_settings = DatabaseSettings()
database = Database(db_settings)

USE_LOCAL_DB = constants.USE_LOCAL_DB
LOCAL_DB_FILE = constants.LOCAL_DB_FILE if USE_LOCAL_DB else None
engine = database.engine
SessionLocal = database.session_factory


def create_tables() -> None:
    """Apply database migrations through the latest revision."""
    database.create_tables()


def upgrade_database(revision: str = "head") -> None:
    """Upgrade the configured database to the requested Alembic revision."""
    database.upgrade_database(revision)


@contextmanager
def get_session() -> Iterator[Session]:
    """Yield a session for custom queries and transactions."""
    with database.get_session() as session:
        yield session


def write_model(model: ModelT) -> ModelT:
    """Insert or update a model using the configured database."""
    return database.write_model(model)


def read_model(
    model_type: type[ModelT],
    primary_key: int | str,
    options: Sequence[ORMOption] = (),
) -> ModelT | None:
    """Read a model by primary key using the configured database."""
    return database.read_model(model_type, primary_key, options)


def read_models(
    model_type: type[ModelT],
    options: Sequence[ORMOption] = (),
) -> list[ModelT]:
    """Read all instances of a model type using the configured database."""
    return database.read_models(model_type, options)
