"""
tests/test_mood_and_rag.py
--------------------------
Unit and integration tests for Module 4:
- Mood check-in endpoint (POST /api/mood)
- 30-day weekly aggregated trends endpoint (GET /api/mood/trends/{user_id})
- RAG selective retrieval & grounding (15 docs, informational filter, grounding rules)
"""

import unittest
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
import models
from main import app
from auth import create_access_token
import rag_service


# Isolated in-memory database
TEST_DATABASE_URL = "sqlite:///:memory:"
test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


class TestMoodAndRAGSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.dependency_overrides[get_db] = override_get_db
        Base.metadata.create_all(bind=test_engine)
        cls.client = TestClient(app)

    def setUp(self):
        app.dependency_overrides[get_db] = override_get_db
        self.db = TestingSessionLocal()
        self.db.query(models.MoodLog).delete()
        self.db.query(models.User).delete()
        self.db.commit()

        self.student = models.User(phone="9111111111", name="Student Maya", role="student")
        self.other_student = models.User(phone="9222222222", name="Student Alex", role="student")
        self.counselor = models.User(phone="9333333333", name="Counselor Dr. Raj", role="counselor")
        self.db.add_all([self.student, self.other_student, self.counselor])
        self.db.commit()

        self.token_student = create_access_token(self.student.id, role="student")
        self.token_other_student = create_access_token(self.other_student.id, role="student")
        self.token_counselor = create_access_token(self.counselor.id, role="counselor")

    def tearDown(self):
        self.db.close()

    # 1. Mood Check-in Submission
    def test_01_submit_mood_checkin(self):
        resp = self.client.post(
            "/api/mood",
            json={"mood_score": 4, "note": "Productive morning studying in library", "stress_level": 2},
            headers={"Authorization": f"Bearer {self.token_student}"}
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["mood_score"], 4)
        self.assertEqual(data["note"], "Productive morning studying in library")

        # Verify DB entry
        entry = self.db.query(models.MoodLog).filter_by(user_id=self.student.id).first()
        self.assertIsNotNone(entry)
        self.assertEqual(entry.mood_score, 4)

    # 2. Mood Check-in Validation Boundaries
    def test_02_mood_checkin_validation_boundaries(self):
        # Score out of bounds (< 1 or > 5)
        resp_low = self.client.post(
            "/api/mood",
            json={"mood_score": 0},
            headers={"Authorization": f"Bearer {self.token_student}"}
        )
        self.assertEqual(resp_low.status_code, 422)

        resp_high = self.client.post(
            "/api/mood",
            json={"mood_score": 6},
            headers={"Authorization": f"Bearer {self.token_student}"}
        )
        self.assertEqual(resp_high.status_code, 422)

    # 3. 30-Day Weekly Trends Aggregation
    def test_03_mood_trends_weekly_aggregation(self):
        now = datetime.now(timezone.utc)
        # Create logs across different weeks
        log1 = models.MoodLog(user_id=self.student.id, mood_score=2, stress_level=4, timestamp=now - timedelta(days=25))
        log2 = models.MoodLog(user_id=self.student.id, mood_score=3, stress_level=3, timestamp=now - timedelta(days=18))
        log3 = models.MoodLog(user_id=self.student.id, mood_score=4, stress_level=2, timestamp=now - timedelta(days=10))
        log4 = models.MoodLog(user_id=self.student.id, mood_score=5, stress_level=1, timestamp=now - timedelta(days=2))
        self.db.add_all([log1, log2, log3, log4])
        self.db.commit()

        resp = self.client.get(
            f"/api/mood/trends/{self.student.id}",
            headers={"Authorization": f"Bearer {self.token_student}"}
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["total_checkins"], 4)
        self.assertAlmostEqual(data["overall_average_mood"], 3.5, places=1)
        self.assertEqual(len(data["weekly_trends"]), 4)

    # 4. Privacy: Other student cannot access another student's mood trends
    def test_04_other_student_cannot_access_mood_trends(self):
        resp = self.client.get(
            f"/api/mood/trends/{self.student.id}",
            headers={"Authorization": f"Bearer {self.token_other_student}"}
        )
        self.assertEqual(resp.status_code, 403)

        # Counselor CAN view student's trends
        resp_counselor = self.client.get(
            f"/api/mood/trends/{self.student.id}",
            headers={"Authorization": f"Bearer {self.token_counselor}"}
        )
        self.assertEqual(resp_counselor.status_code, 200)

    # 5. RAG: Selective Retrieval Filtering
    def test_05_rag_selective_retrieval(self):
        # Chit-chat queries should NOT trigger RAG
        self.assertFalse(rag_service.is_informational_query("hi"))
        self.assertFalse(rag_service.is_informational_query("hello"))
        self.assertFalse(rag_service.is_informational_query("ok cool"))
        self.assertFalse(rag_service.is_informational_query("thanks"))

        # Informational / Coping questions SHOULD trigger RAG
        self.assertTrue(rag_service.is_informational_query("how do I do 4-4-4 breathing?"))
        self.assertTrue(rag_service.is_informational_query("tips for exam stress"))
        self.assertTrue(rag_service.is_informational_query("can you explain CBT reframing?"))
        self.assertTrue(rag_service.is_informational_query("how can I deal with insomnia?"))
        self.assertTrue(rag_service.is_informational_query("what can nanba help with?"))

    # 6. RAG: Knowledge Base indexing & Top-3 Retrieval
    def test_06_rag_retrieves_grounding_chunks(self):
        res = rag_service.retrieve_grounding_context("how can I practice box breathing?", top_k=3)
        self.assertIsNotNone(res)
        self.assertIn("formatted_context", res)
        self.assertTrue(len(res["sources"]) >= 1)
        self.assertIn("Breathing", res["formatted_context"])

    # 7. RAG: Grounding Rules Injection into System Prompt
    def test_07_rag_injects_grounding_into_prompt(self):
        sample_context = {
            "formatted_context": "[Breathing Exercises] Inhale for 4 seconds, hold for 4 seconds.",
            "sources": ["Breathing Exercises"]
        }
        injected = rag_service.inject_grounding_to_prompt("You are Nanba.", sample_context)
        self.assertIn("CAMPUS WELLBEING KNOWLEDGE BASE", injected)
        self.assertIn("GROUNDING RULES", injected)
        self.assertIn("Inhale for 4 seconds", injected)


if __name__ == "__main__":
    unittest.main()
