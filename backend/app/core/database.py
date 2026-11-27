import threading
from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    url = settings.DATABASE_URL
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(url, connect_args=connect_args, future=True, pool_pre_ping=True)

    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)

_init_lock = threading.Lock()
_db_initialized = False


def ensure_database_initialized() -> None:
    """Create schema and seed reference/demo data once per process (serverless-safe)."""
    global _db_initialized
    if _db_initialized:
        return
    with _init_lock:
        if _db_initialized:
            return
        # Import models so Base.metadata has all tables registered before create_all.
        import app.models  # noqa: F401
        from app.services.ir_reference import ensure_ir_reference_data
        from app.services.seed import seed_demo_data

        settings = get_settings()
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            ensure_ir_reference_data(db)
            if settings.SEED_DEMO_DATA:
                seed_demo_data(db)
        except IntegrityError:
            db.rollback()
        finally:
            db.close()
        _db_initialized = True


def get_db() -> Generator[Session, None, None]:
    ensure_database_initialized()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
