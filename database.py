"""
database.py
-----------
Central database configuration and adapter for Nanba AI.

Supports dual-engine architecture:
- SQLite (default for local development, zero-config file: nanba.db)
- MongoDB Atlas (production scalable cloud database)

Switchable via environment variable:
    DB_ENGINE="sqlite" | "mongo"
"""

import os
from typing import Optional
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv

load_dotenv()

# Engine selection: "sqlite" (default local) or "mongo" (MongoDB Atlas)
DB_ENGINE = os.getenv("DB_ENGINE", "sqlite").lower()

# Relational / SQLite Configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./nanba.db")
connect_args = {"check_same_thread": False} if "sqlite" in DATABASE_URL else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# MongoDB Atlas Configuration & Adapter
MONGODB_URI = os.getenv("MONGODB_URI", "")
MONGODB_DB_NAME = os.getenv("MONGODB_DB_NAME", "nanba")

_mongo_client = None


def get_mongo_client():
    """
    Returns a cached PyMongo MongoClient connected to MongoDB Atlas.
    """
    global _mongo_client
    if _mongo_client is None:
        if not MONGODB_URI:
            raise ValueError(
                "MONGODB_URI is not configured in environment. "
                "Set MONGODB_URI in .env or switch DB_ENGINE=sqlite for local development."
            )
        from pymongo import MongoClient
        _mongo_client = MongoClient(
            MONGODB_URI,
            serverSelectionTimeoutMS=5000,
            appName="NanbaAI",
        )
    return _mongo_client


def get_mongo_db():
    """
    Returns the target database in MongoDB Atlas.
    """
    client = get_mongo_client()
    return client[MONGODB_DB_NAME]


def init_mongo_indexes():
    """
    Initializes indexes for MongoDB Atlas collections,
    including the critical 90-day TTL index on conversations.
    """
    db = get_mongo_db()

    # 90-Day TTL index on conversations for student privacy compliance
    # (90 days = 90 * 24 * 60 * 60 = 7,776,000 seconds)
    TTL_SECONDS_90_DAYS = 90 * 24 * 60 * 60
    db.conversations.create_index(
        [("created_at", 1)],
        expireAfterSeconds=TTL_SECONDS_90_DAYS,
        name="conversations_90day_ttl_idx"
    )
    db.conversations.create_index([("user_id", 1)], name="conversations_user_id_idx")
    db.conversations.create_index([("session_id", 1)], name="conversations_session_id_idx")

    # Users collection
    db.users.create_index([("phone", 1)], unique=True, name="users_phone_unique_idx")

    # Trusted contacts collection
    db.trusted_contacts.create_index([("user_id", 1)], name="trusted_contacts_user_idx")

    # Audit logs collection
    db.audit_logs.create_index([("user_id", 1), ("created_at", -1)], name="audit_logs_user_time_idx")

    # Complaints collection
    db.complaints.create_index([("user_id", 1)], name="complaints_user_idx")
    db.complaints.create_index([("status", 1)], name="complaints_status_idx")

    # Safety & risk collections
    db.risk_events.create_index([("user_id", 1), ("created_at", -1)], name="risk_events_user_time_idx")
    db.escalations.create_index([("status", 1)], name="escalations_status_idx")

    print(f"[MongoDB Atlas] Connected to database '{MONGODB_DB_NAME}'. Indexes and 90-day TTL created.")


def get_db():
    """
    FastAPI dependency yielding a SQLAlchemy DB session for relational storage.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_active_db_engine() -> str:
    """
    Returns current active engine: 'sqlite' or 'mongo'.
    """
    return DB_ENGINE
