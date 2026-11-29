"""
database.py
-----------
Central SQLAlchemy configuration for Nanba AI.

For the MVP we use SQLite (file-based, zero-config). Swapping to
Postgres later only requires changing DATABASE_URL and dropping the
SQLite-only connect_args.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# SQLite file lives alongside the app. "check_same_thread=False" is
# required because FastAPI can hand a request to a different thread
# than the one that created the connection.
DATABASE_URL = "sqlite:///./nanba.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

# Each request gets its own Session instance from this factory.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# All ORM models inherit from this Base so metadata.create_all()
# knows what tables to create.
Base = declarative_base()


def get_db():
    """
    FastAPI dependency that yields a DB session and guarantees it's
    closed after the request finishes, even if an exception occurs.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
