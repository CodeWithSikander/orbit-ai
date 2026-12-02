"""Database engine factory shared by the application and local setup commands."""

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import NoSuchModuleError


def create_engine_for_url(database_url: str) -> Engine:
    """Create an engine with the application's SQLite/PostgreSQL defaults."""
    is_sqlite = make_url(database_url).get_backend_name() == "sqlite"
    try:
        if is_sqlite:
            engine: Engine = create_engine(
                database_url,
                connect_args={"check_same_thread": False},
            )

            @event.listens_for(engine, "connect")
            def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()
        else:
            engine = create_engine(database_url, pool_pre_ping=True)
    except (ImportError, NoSuchModuleError):
        raise RuntimeError(
            "Unable to load the database driver configured by DATABASE_URL."
        ) from None
    return engine
