from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import get_settings


def normalize_database_url(database_url: str) -> str:
    url = database_url.strip()
    if url.startswith("postgres://"):
        return "postgresql://" + url[len("postgres://") :]
    return url


def _ensure_sqlite_directory(database_url: str) -> None:
    if not database_url.startswith("sqlite") or "mode=memory" in database_url:
        return
    db_path = make_url(database_url).database
    if not db_path or db_path == ":memory:":
        return
    parent = Path(db_path).expanduser().parent
    if str(parent) not in ("", "."):
        parent.mkdir(parents=True, exist_ok=True)


def build_engine(database_url: str | None = None, db_schema: str | None = None):
    settings = get_settings()
    url = normalize_database_url(database_url or settings.resq_database_url)
    is_sqlite = url.startswith("sqlite")

    if is_sqlite:
        _ensure_sqlite_directory(url)
        eng = create_engine(
            url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.close()

        return eng

    eng = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=10,
        pool_timeout=30,
        future=True,
    )
    schema = (settings.resq_db_schema if db_schema is None else db_schema).strip()
    if schema:
        eng = eng.execution_options(schema_translate_map={None: schema})
    return eng


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
