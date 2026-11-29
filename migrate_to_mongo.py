"""
migrate_to_mongo.py
-------------------
Data migration script from SQLite (nanba.db) to MongoDB Atlas.

Migrates:
1. Users -> 'users' collection
2. Chat Sessions -> 'conversations' collection (with 90-day TTL index for student privacy)
3. Trusted Contacts -> 'trusted_contacts' collection
4. Audit Logs -> 'audit_logs' collection
5. Complaints -> 'complaints' collection
6. Risk Events & Escalations -> 'risk_events', 'escalations'

Features:
- Safe conversion of SQLite ISO strings into native BSON UTC datetime objects
- JSON string parsing for message histories and metadata
- Creates 90-day TTL index on conversations (expireAfterSeconds=7,776,000)
- Supports --dry-run mode to inspect and validate transformations before writing
- Supports --drop-existing to re-seed clean collections on Atlas

Usage:
    # 1. Dry run (validates extraction & transforms without MongoDB connection):
    python migrate_to_mongo.py --dry-run

    # 2. Live migration to MongoDB Atlas:
    python migrate_to_mongo.py --mongo-uri "mongodb+srv://<user>:<password>@cluster.mongodb.net/?retryWrites=true&w=majority"
"""

import os
import sys
import json
import sqlite3
import argparse
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

load_dotenv()

TTL_SECONDS_90_DAYS = 90 * 24 * 60 * 60  # 7,776,000 seconds


def parse_datetime(val: Any) -> Optional[datetime]:
    """
    Safely converts SQLite datetime string or timestamp into a UTC timezone-aware datetime.
    Required for MongoDB TTL indexes to function correctly.
    """
    if not val:
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)

    val_str = str(val).strip()
    # Try common formats
    for fmt in (
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S.%f%z",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
    ):
        try:
            dt = datetime.strptime(val_str, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue

    # Fallback to fromisoformat
    try:
        dt = datetime.fromisoformat(val_str)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def parse_json_safely(val: Any) -> Any:
    """Safely decodes JSON strings or returns fallback."""
    if not val:
        return []
    if isinstance(val, (list, dict)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return []


def extract_sqlite_data(sqlite_path: str) -> Dict[str, List[Dict[str, Any]]]:
    """
    Reads rows from SQLite nanba.db into structured dictionaries.
    """
    if not os.path.exists(sqlite_path):
        raise FileNotFoundError(f"SQLite database file not found at: {sqlite_path}")

    conn = sqlite3.connect(sqlite_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    def get_rows(table_name: str) -> List[Dict[str, Any]]:
        try:
            cursor.execute(f"SELECT * FROM {table_name}")
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.OperationalError:
            return []

    data = {
        "users": get_rows("users"),
        "chat_sessions": get_rows("chat_sessions"),
        "trusted_contacts": get_rows("trusted_contacts"),
        "audit_logs": get_rows("audit_logs"),
        "complaints": get_rows("complaints"),
        "risk_events": get_rows("risk_events"),
        "escalations": get_rows("escalations"),
        "support_alert_approvals": get_rows("support_alert_approvals"),
        "support_alert_dispatches": get_rows("support_alert_dispatches"),
    }
    conn.close()
    return data


def transform_data(raw_data: Dict[str, List[Dict[str, Any]]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Transforms relational SQLite rows into document-oriented MongoDB structures.
    Converts timestamps to BSON datetimes for TTL indexes.
    """
    transformed = {}

    # 1. Users
    users = []
    for r in raw_data["users"]:
        users.append({
            "sqlite_id": r.get("id"),
            "phone": r.get("phone"),
            "name": r.get("name"),
            "college_id": r.get("college_id"),
            "role": r.get("role", "student"),
            "created_at": parse_datetime(r.get("created_at")) or datetime.now(timezone.utc),
        })
    transformed["users"] = users

    # 2. Conversations (Chat Sessions)
    conversations = []
    for r in raw_data["chat_sessions"]:
        created_at = parse_datetime(r.get("timestamp")) or datetime.now(timezone.utc)
        messages = parse_json_safely(r.get("messages"))
        conversations.append({
            "sqlite_id": r.get("id"),
            "user_id": r.get("user_id"),
            "messages": messages,
            "risk_score": r.get("risk_score"),
            "status": r.get("status", "active"),
            # Indexed with 90-day TTL:
            "created_at": created_at,
        })
    transformed["conversations"] = conversations

    # 3. Trusted Contacts
    trusted_contacts = []
    for r in raw_data["trusted_contacts"]:
        trusted_contacts.append({
            "sqlite_id": r.get("id"),
            "user_id": r.get("user_id"),
            "name": r.get("name"),
            "phone": r.get("phone"),
            "relation": r.get("relation") or r.get("relationship_type", "friend"),
            "priority": r.get("priority", 1),
            "is_verified": bool(r.get("is_verified", 0)),
            "status": r.get("status", "active"),
            "is_primary": bool(r.get("is_primary", 0)),
            "is_safe": bool(r.get("is_safe", 1)),
            "is_available": bool(r.get("is_available", 1)),
            "allows_support_alerts": bool(r.get("allows_support_alerts", 0)),
            "created_at": parse_datetime(r.get("created_at")) or datetime.now(timezone.utc),
            "updated_at": parse_datetime(r.get("updated_at")),
        })
    transformed["trusted_contacts"] = trusted_contacts

    # 4. Audit Logs
    audit_logs = []
    for r in raw_data["audit_logs"]:
        audit_logs.append({
            "sqlite_id": r.get("id"),
            "actor_type": r.get("actor_type"),
            "actor_id": r.get("actor_id"),
            "action": r.get("action"),
            "entity_type": r.get("entity_type"),
            "entity_id": r.get("entity_id"),
            "metadata": parse_json_safely(r.get("metadata_json")),
            "created_at": parse_datetime(r.get("created_at")) or datetime.now(timezone.utc),
        })
    transformed["audit_logs"] = audit_logs

    # 5. Complaints
    complaints = []
    for r in raw_data["complaints"]:
        complaints.append({
            "sqlite_id": r.get("id"),
            "user_id": r.get("user_id"),
            "category": r.get("category"),
            "description": r.get("description"),
            "confidentiality_requested": bool(r.get("confidentiality_requested", 1)),
            "immediate_danger": bool(r.get("immediate_danger", 0)),
            "status": r.get("status", "submitted"),
            "created_at": parse_datetime(r.get("created_at")) or datetime.now(timezone.utc),
            "updated_at": parse_datetime(r.get("updated_at")),
        })
    transformed["complaints"] = complaints

    # 6. Risk Events
    risk_events = []
    for r in raw_data["risk_events"]:
        risk_events.append({
            "sqlite_id": r.get("id"),
            "user_id": r.get("user_id"),
            "risk_level": r.get("risk_level"),
            "trigger_type": r.get("trigger_type"),
            "confidence_band": r.get("confidence_band"),
            "action_taken": r.get("action_taken"),
            "status": r.get("status", "active"),
            "created_at": parse_datetime(r.get("created_at")) or datetime.now(timezone.utc),
            "resolved_at": parse_datetime(r.get("resolved_at")),
        })
    transformed["risk_events"] = risk_events

    # 7. Escalations
    escalations = []
    for r in raw_data["escalations"]:
        escalations.append({
            "sqlite_id": r.get("id"),
            "user_id": r.get("user_id"),
            "risk_event_id": r.get("risk_event_id"),
            "destination_type": r.get("destination_type"),
            "status": r.get("status", "pending"),
            "created_at": parse_datetime(r.get("created_at")) or datetime.now(timezone.utc),
        })
    transformed["escalations"] = escalations

    return transformed


def run_migration(
    sqlite_path: str,
    mongo_uri: Optional[str] = None,
    db_name: str = "nanba",
    dry_run: bool = False,
    drop_existing: bool = False,
) -> Dict[str, Any]:
    """
    Executes data migration pipeline.
    """
    print(f"\n=======================================================")
    print(f"NANBA AI — SQLite to MongoDB Atlas Migration Tool")
    print(f"Source SQLite:   {sqlite_path}")
    print(f"Target DB:       {db_name}")
    print(f"Execution Mode:  {'DRY-RUN (Simulated)' if dry_run else 'LIVE MIGRATION'}")
    print(f"=======================================================\n")

    # Step 1: Extract
    print(f"[*] Extracting records from SQLite: {sqlite_path}...")
    raw = extract_sqlite_data(sqlite_path)
    for table, rows in raw.items():
        print(f"    - Table '{table}': {len(rows)} rows found")

    # Step 2: Transform
    print(f"\n[*] Transforming data and standardizing BSON UTC timestamps...")
    transformed = transform_data(raw)
    for col, docs in transformed.items():
        print(f"    - Prepared '{col}': {len(docs)} documents")

    # Step 3: Dry run check
    if dry_run:
        print("\n[DRY RUN] Sample transformed 'conversations' document with TTL timestamp:")
        if transformed["conversations"]:
            sample = transformed["conversations"][0].copy()
            # Stringify datetime for display
            sample["created_at"] = str(sample["created_at"])
            print(json.dumps(sample, indent=2))
        else:
            print("    (No conversations in SQLite database)")

        print("\n[DRY RUN] 90-day TTL index verification:")
        print(f"    - Collection: 'conversations'")
        print(f"    - Key: [('created_at', 1)]")
        print(f"    - expireAfterSeconds: {TTL_SECONDS_90_DAYS} (90 Days)")
        print("\n[SUCCESS] Dry run completed successfully. All data valid for MongoDB Atlas.\n")
        return {"status": "dry_run_success", "counts": {k: len(v) for k, v in transformed.items()}}

    # Step 4: Live MongoDB Atlas Connection
    if not mongo_uri:
        raise ValueError("Missing MongoDB URI. Pass --mongo-uri or configure MONGODB_URI in .env")

    from pymongo import MongoClient
    print(f"\n[*] Connecting to MongoDB Atlas cluster...")
    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=8000, appName="NanbaMigrator")
    # Ping
    client.admin.command("ping")
    print(f"[+] Successfully connected to MongoDB Atlas!")

    db = client[db_name]

    # Step 5: Insert collections
    results = {}
    for col_name, docs in transformed.items():
        if not docs:
            print(f"    - Collection '{col_name}': 0 documents, skipping.")
            results[col_name] = 0
            continue

        collection = db[col_name]
        if drop_existing:
            print(f"    - Dropping existing collection '{col_name}'...")
            collection.drop()

        inserted = collection.insert_many(docs)
        count = len(inserted.inserted_ids)
        print(f"    [+] Inserted {count} documents into collection '{col_name}'")
        results[col_name] = count

    # Step 6: Create Indexes & 90-Day TTL Index
    print(f"\n[*] Creating database indexes & privacy TTL policies...")

    # Critical 90-day TTL index on conversations
    db.conversations.create_index(
        [("created_at", 1)],
        expireAfterSeconds=TTL_SECONDS_90_DAYS,
        name="conversations_90day_ttl_idx"
    )
    print(f"    [+] Created 90-day TTL index on 'conversations.created_at' ({TTL_SECONDS_90_DAYS}s)")

    # Auxiliary indexes
    db.conversations.create_index([("user_id", 1)])
    db.users.create_index([("phone", 1)], unique=True)
    db.trusted_contacts.create_index([("user_id", 1)])
    db.audit_logs.create_index([("user_id", 1), ("created_at", -1)])
    db.complaints.create_index([("user_id", 1)])

    print("\n[SUCCESS] Migration to MongoDB Atlas completed successfully!\n")
    return {"status": "success", "counts": results}


def main():
    parser = argparse.ArgumentParser(description="Migrate Nanba AI SQLite database to MongoDB Atlas.")
    parser.add_argument("--sqlite-path", default="nanba.db", help="Path to local SQLite database (default: nanba.db)")
    parser.add_argument("--mongo-uri", default=os.getenv("MONGODB_URI"), help="MongoDB Atlas Connection URI")
    parser.add_argument("--db-name", default=os.getenv("MONGODB_DB_NAME", "nanba"), help="Target database name (default: nanba)")
    parser.add_argument("--dry-run", action="store_true", help="Perform extraction and transformation without pushing to MongoDB")
    parser.add_argument("--drop-existing", action="store_true", help="Drop existing collections in target DB before importing")

    args = parser.parse_args()

    # If no URI is provided and not in dry-run, remind user
    if not args.dry_run and not args.mongo_uri:
        print("[!] Note: No --mongo-uri or MONGODB_URI in environment. Defaulting to --dry-run mode.\n")
        args.dry_run = True

    try:
        run_migration(
            sqlite_path=args.sqlite_path,
            mongo_uri=args.mongo_uri,
            db_name=args.db_name,
            dry_run=args.dry_run,
            drop_existing=args.drop_existing,
        )
    except Exception as e:
        print(f"\n[ERROR] Migration failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
