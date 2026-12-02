
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from app.core.config import settings


_database_url = make_url(settings.database_url)
_engine_options = {"pool_pre_ping": True}
if _database_url.get_backend_name() == "sqlite":
    _engine_options["connect_args"] = {"check_same_thread": False}
engine = create_engine(settings.database_url, **_engine_options)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


def initialize_database():
    if _database_url.get_backend_name() == "sqlite" and _database_url.database not in (None, ":memory:"):
        Path(_database_url.database).parent.mkdir(parents=True, exist_ok=True)
    if _database_url.get_backend_name() == "postgresql":
        with engine.begin() as connection:
            connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
