"""
tests/test_mongo_migration.py
-----------------------------
Unit tests for Module 3: MongoDB Atlas adapter, schema transformation,
and 90-day TTL privacy index configuration.
"""

import unittest
from datetime import datetime, timezone
import database
from migrate_to_mongo import (
    parse_datetime,
    parse_json_safely,
    transform_data,
    TTL_SECONDS_90_DAYS,
)


class TestMongoMigrationSuite(unittest.TestCase):
    def test_01_parse_datetime_iso_and_sqlite_formats(self):
        # SQLite microsecond format
        dt1 = parse_datetime("2026-09-29 06:43:59.615191")
        self.assertIsNotNone(dt1)
        self.assertEqual(dt1.year, 2026)
        self.assertEqual(dt1.tzinfo, timezone.utc)

        # ISO format with timezone
        dt2 = parse_datetime("2026-11-29T16:00:00+00:00")
        self.assertIsNotNone(dt2)
        self.assertEqual(dt2.month, 11)

        # None / invalid fallback
        self.assertIsNone(parse_datetime(None))
        self.assertIsNone(parse_datetime(""))

    def test_02_parse_json_safely(self):
        valid_json = '[{"role": "user", "text": "hello"}]'
        parsed = parse_json_safely(valid_json)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["role"], "user")

        # Invalid fallback to empty list
        self.assertEqual(parse_json_safely("invalid-json{"), [])
        self.assertEqual(parse_json_safely(None), [])

    def test_03_transform_data_conversations_has_bson_datetime_for_ttl(self):
        raw_data = {
            "users": [
                {"id": 1, "phone": "9876543210", "name": "Test User", "college_id": "C101", "role": "student", "created_at": "2026-11-01 10:00:00"}
            ],
            "chat_sessions": [
                {
                    "id": 10,
                    "user_id": 1,
                    "messages": '[{"role": "user", "text": "stressed about exams"}]',
                    "risk_score": 0.2,
                    "timestamp": "2026-11-01 10:05:00",
                    "status": "active",
                }
            ],
            "trusted_contacts": [],
            "audit_logs": [],
            "complaints": [],
            "risk_events": [],
            "escalations": [],
            "support_alert_approvals": [],
            "support_alert_dispatches": [],
        }

        transformed = transform_data(raw_data)

        # Check users
        self.assertEqual(len(transformed["users"]), 1)
        self.assertEqual(transformed["users"][0]["phone"], "9876543210")
        self.assertIsInstance(transformed["users"][0]["created_at"], datetime)

        # Check conversations (for 90-day TTL)
        self.assertEqual(len(transformed["conversations"]), 1)
        conv = transformed["conversations"][0]
        self.assertEqual(conv["sqlite_id"], 10)
        self.assertIsInstance(conv["created_at"], datetime)
        self.assertEqual(conv["created_at"].tzinfo, timezone.utc)
        self.assertEqual(len(conv["messages"]), 1)

    def test_04_ttl_seconds_constant(self):
        # 90 days = 7,776,000 seconds
        expected_seconds = 90 * 24 * 60 * 60
        self.assertEqual(TTL_SECONDS_90_DAYS, expected_seconds)
        self.assertEqual(TTL_SECONDS_90_DAYS, 7776000)

    def test_05_database_adapter_engine_fallback(self):
        # Local development defaults to sqlite
        engine_type = database.get_active_db_engine()
        self.assertIn(engine_type, ["sqlite", "mongo"])

        # get_db yields session in sqlite mode
        if engine_type == "sqlite":
            gen = database.get_db()
            session = next(gen)
            self.assertIsNotNone(session)
            # Finish generator
            try:
                next(gen)
            except StopIteration:
                pass


if __name__ == "__main__":
    unittest.main()
