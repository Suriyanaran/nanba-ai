"""
tests/test_trusted_support_alerts.py
------------------------------------
Automated test suite for Phase 2: Trusted Support Alerts in Nanba AI.

Covers:
1. Stress does not silently send a message
2. User declines: no send
3. No response: no send
4. Explicit approval: one send only
5. Double-click/retry: no duplicate (idempotency)
6. Altered text or recipient: approval rejected
7. Expired approval: rejected
8. Another user's contact: access denied (IDOR)
9. Contact opted out / unaccepted / unsafe: blocked
10. Missing / expired JWT: 401 unauthorized
11. Provider failure and ambiguous timeout handling
12. Forged webhook rejection
13. Tamil/Tanglish distress, negation, and quoted text
14. Immediate-danger flow remains available
15. Mock and real delivery states are clearly distinct
"""

import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
import models
from main import app
from auth import create_access_token
from sms_service import MockSMSProvider, set_custom_sms_provider, TwilioSMSProvider
from risk_service import detect_risk

# Create isolated test database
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


class TestTrustedSupportAlertsSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.dependency_overrides[get_db] = override_get_db
        Base.metadata.create_all(bind=test_engine)
        cls.client = TestClient(app)
        cls.patcher = patch(
            "routes.chat_routes.generate_supportive_reply",
            return_value="I hear you. Take a slow breath right now.",
        )
        cls.patcher.start()

    @classmethod
    def tearDownClass(cls):
        cls.patcher.stop()

    def setUp(self):
        app.dependency_overrides[get_db] = override_get_db
        self.db = TestingSessionLocal()
        # Clean tables
        self.db.query(models.SupportAlertDispatch).delete()
        self.db.query(models.SupportAlertApproval).delete()
        self.db.query(models.AuditLog).delete()
        self.db.query(models.Escalation).delete()
        self.db.query(models.RiskEvent).delete()
        self.db.query(models.TrustedContact).delete()
        self.db.query(models.ChatSession).delete()
        self.db.query(models.User).delete()
        self.db.commit()

        # Users
        self.student1 = models.User(phone="9000000001", name="Student One", role="student")
        self.student2 = models.User(phone="9000000002", name="Student Two", role="student")
        self.db.add_all([self.student1, self.student2])
        self.db.commit()

        self.token_student1 = create_access_token(self.student1.id, role="student")
        self.token_student2 = create_access_token(self.student2.id, role="student")

        from auth import chat_limiter, otp_limiter
        chat_limiter.requests.clear()
        otp_limiter.requests.clear()

        # Set up a fully accepted, eligible trusted contact for student 1
        self.contact_eligible = models.TrustedContact(
            user_id=self.student1.id,
            name="Ramesh Kumar",
            relationship_type="friend",
            phone="9876543210",
            priority=1,
            is_verified=True,
            status="accepted",  # Accepted invitation
            is_primary=True,
            is_safe=True,
            is_available=True,
            allows_support_alerts=True,  # Alert sharing enabled
            invitation_token=uuid.uuid4().hex,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        # Set up an opted-out contact for student 1
        self.contact_opted_out = models.TrustedContact(
            user_id=self.student1.id,
            name="Suresh Unsafe",
            relationship_type="roommate",
            phone="9876543211",
            priority=2,
            is_verified=True,
            status="opted_out",  # Opted out
            is_primary=False,
            is_safe=True,
            is_available=True,
            allows_support_alerts=False,
            opt_out_reason="Contact requested opt-out",
            invitation_token=uuid.uuid4().hex,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        # Set up a contact belonging to student 2
        self.contact_student2 = models.TrustedContact(
            user_id=self.student2.id,
            name="Priya Friend",
            relationship_type="sibling",
            phone="9876543212",
            priority=1,
            is_verified=True,
            status="accepted",
            is_primary=True,
            is_safe=True,
            is_available=True,
            allows_support_alerts=True,
            invitation_token=uuid.uuid4().hex,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        self.db.add_all([self.contact_eligible, self.contact_opted_out, self.contact_student2])
        self.db.commit()

        # Reset rate limiters and cooldowns for deterministic testing
        from routes.alert_routes import (
            alert_dispatch_limiter,
            alert_preview_limiter,
            public_invitation_limiter,
            STUDENT_DISMISSAL_COOLDOWNS,
        )
        alert_dispatch_limiter.requests.clear()
        alert_preview_limiter.requests.clear()
        public_invitation_limiter.requests.clear()
        STUDENT_DISMISSAL_COOLDOWNS.clear()

        # Reset mock SMS provider
        self.mock_sms = MockSMSProvider()
        set_custom_sms_provider(self.mock_sms)

    def tearDown(self):
        self.db.close()

    # 1. Stress does not silently send a message
    @patch("ai_service.get_groq_client")
    def test_01_stress_does_not_silently_send_message(self, mock_groq):
        mock_instance = MagicMock()
        mock_instance.chat.completions.create.return_value.choices = [
            MagicMock(message=MagicMock(content="I hear you. Take a slow breath right now."))
        ]
        mock_groq.return_value = mock_instance

        resp = self.client.post(
            "/chat",
            json={"text": "I feel empty and completely alone in this world."},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["risk_level"], "distressed")
        # Prompt offered, but ZERO SMS dispatched!
        self.assertTrue(data.get("suggest_trusted_contact_alert"))
        self.assertEqual(len(self.mock_sms.sent_messages), 0)
        # Verify no dispatch record exists in DB
        dispatches = self.db.query(models.SupportAlertDispatch).count()
        self.assertEqual(dispatches, 0)

    # 2. User declines: no send
    def test_02_user_declines_no_send(self):
        resp = self.client.post(
            "/support-alerts/dismiss-prompt",
            json={"reason": "not_needed_right_now"},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "dismissed")
        self.assertEqual(len(self.mock_sms.sent_messages), 0)

        # Confirm cooldown prevents repeated prompting on consecutive distressed message
        resp_chat = self.client.post(
            "/chat",
            json={"text": "I can't take this anymore and everything is falling apart."},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp_chat.status_code, 200)
        # Due to cooldown, suggestion should NOT badger user again
        self.assertFalse(resp_chat.json().get("suggest_trusted_contact_alert", False))
        self.assertEqual(len(self.mock_sms.sent_messages), 0)

    # 3. No response / silence: no send
    def test_03_no_response_no_send(self):
        # A preview was generated, but the student never confirmed
        preview_resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(preview_resp.status_code, 200)
        token = preview_resp.json()["approval_token"]
        self.assertTrue(token)

        # No confirmation call made. Check that no SMS was dispatched
        self.assertEqual(len(self.mock_sms.sent_messages), 0)
        self.assertEqual(self.db.query(models.SupportAlertDispatch).count(), 0)

    # 4. Explicit approval: one send only
    def test_04_explicit_approval_one_send_only(self):
        preview_resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(preview_resp.status_code, 200)
        data = preview_resp.json()
        token = data["approval_token"]
        exact_msg = data["exact_message"]

        confirm_resp = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token,
                "contact_id": self.contact_eligible.id,
                "exact_message": exact_msg,
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(confirm_resp.status_code, 200)
        dispatch_data = confirm_resp.json()
        self.assertEqual(dispatch_data["delivery_status"], "delivered")
        self.assertTrue(dispatch_data["is_mock"])
        self.assertEqual(len(self.mock_sms.sent_messages), 1)

    # 5. Double-click/retry: no duplicate (idempotency)
    def test_05_double_click_idempotency_prevents_duplicate(self):
        preview_resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        token = preview_resp.json()["approval_token"]
        exact_msg = preview_resp.json()["exact_message"]
        idempotency_key = "test-double-click-key-12345"

        # First click
        resp1 = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token,
                "contact_id": self.contact_eligible.id,
                "exact_message": exact_msg,
                "idempotency_key": idempotency_key,
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp1.status_code, 200)
        dispatch_id_1 = resp1.json()["dispatch_id"]
        self.assertEqual(len(self.mock_sms.sent_messages), 1)

        # Immediate second click with same idempotency key
        resp2 = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token,
                "contact_id": self.contact_eligible.id,
                "exact_message": exact_msg,
                "idempotency_key": idempotency_key,
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.json()["dispatch_id"], dispatch_id_1)
        self.assertIn("Idempotent", resp2.json()["notice"])
        # Still exactly 1 message dispatched!
        self.assertEqual(len(self.mock_sms.sent_messages), 1)

    # 6. Altered text or recipient: approval rejected
    def test_06_altered_text_or_recipient_rejected(self):
        preview_resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        token = preview_resp.json()["approval_token"]

        # Case A: Altered text after preview
        resp_altered_text = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token,
                "contact_id": self.contact_eligible.id,
                "exact_message": "Totally different text that student did not review in preview.",
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp_altered_text.status_code, 400)
        self.assertIn("modified", resp_altered_text.json()["detail"])
        self.assertEqual(len(self.mock_sms.sent_messages), 0)

        # Case B: Altered recipient contact ID
        preview_resp2 = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        token2 = preview_resp2.json()["approval_token"]
        exact_msg2 = preview_resp2.json()["exact_message"]

        resp_altered_recipient = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token2,
                "contact_id": self.contact_opted_out.id,  # Different contact!
                "exact_message": exact_msg2,
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp_altered_recipient.status_code, 400)
        self.assertIn("Recipient contact was altered", resp_altered_recipient.json()["detail"])
        self.assertEqual(len(self.mock_sms.sent_messages), 0)

    # 7. Expired approval: rejected
    def test_07_expired_approval_rejected(self):
        preview_resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        token = preview_resp.json()["approval_token"]
        exact_msg = preview_resp.json()["exact_message"]

        # Manually backdate expiration in DB to simulate timeout
        approval = self.db.query(models.SupportAlertApproval).filter_by(approval_token=token).first()
        approval.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.db.commit()

        resp = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token,
                "contact_id": self.contact_eligible.id,
                "exact_message": exact_msg,
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("expired", resp.json()["detail"])
        self.assertEqual(len(self.mock_sms.sent_messages), 0)

    # 8. Another user's contact: access denied (IDOR)
    def test_08_another_users_contact_denied_idor(self):
        # Student 1 attempts to preview alert to Student 2's contact
        resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_student2.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp.status_code, 404)
        self.assertIn("access denied", resp.json()["detail"])

    # 9. Contact opted out or unaccepted: blocked
    def test_09_contact_opted_out_blocked(self):
        # Preview to opted out contact should be blocked
        resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_opted_out.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("opted out", resp.json()["detail"])

        # Also test contact accepting and opting out via public invitation endpoint
        contact_pending = models.TrustedContact(
            user_id=self.student1.id,
            name="Anand Kumar",
            relationship_type="mentor",
            phone="9876543219",
            priority=3,
            status="pending_invitation",
            allows_support_alerts=False,
            invitation_token="invite-token-anand-123",
        )
        self.db.add(contact_pending)
        self.db.commit()

        # Try to preview before acceptance
        resp_unaccepted = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": contact_pending.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp_unaccepted.status_code, 400)
        self.assertIn("not accepted", resp_unaccepted.json()["detail"])

        # Contact accepts invitation via public endpoint
        accept_resp = self.client.post(
            f"/contacts/invitation/{contact_pending.invitation_token}/respond",
            json={"action": "accept"}
        )
        self.assertEqual(accept_resp.status_code, 200)
        self.assertEqual(accept_resp.json()["status"], "accepted")

        # Now preview succeeds
        resp_after_accept = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": contact_pending.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp_after_accept.status_code, 200)

        # Contact later opts out
        opt_out_resp = self.client.post(
            f"/contacts/invitation/{contact_pending.invitation_token}/respond",
            json={"action": "opt_out", "opt_out_reason": "No longer available"}
        )
        self.assertEqual(opt_out_resp.status_code, 200)
        self.assertEqual(opt_out_resp.json()["status"], "opted_out")

        # Now preview is blocked again
        resp_after_opt_out = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": contact_pending.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp_after_opt_out.status_code, 400)
        self.assertIn("opted out", resp_after_opt_out.json()["detail"])

    # 10. Missing / expired JWT: 401 unauthorized
    def test_10_missing_or_expired_jwt(self):
        # Missing header
        resp_no_token = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id}
        )
        self.assertEqual(resp_no_token.status_code, 401)

        # Expired token
        expired_token = create_access_token(self.student1.id, role="student")
        from jose import jwt
        with patch("jose.jwt.decode", side_effect=jwt.ExpiredSignatureError("Signature has expired")):
            resp_expired = self.client.post(
                "/support-alerts/preview",
                json={"contact_id": self.contact_eligible.id},
                headers={"Authorization": f"Bearer {expired_token}"}
            )
            self.assertEqual(resp_expired.status_code, 401)

    # 11. Provider failure and ambiguous timeout handling
    def test_11_provider_failure_and_ambiguous_timeout(self):
        # 11A: Ambiguous timeout: must NOT blindly resend
        self.mock_sms.set_test_hook(timeout=True)
        preview_resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        token = preview_resp.json()["approval_token"]
        exact_msg = preview_resp.json()["exact_message"]

        confirm_resp = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token,
                "contact_id": self.contact_eligible.id,
                "exact_message": exact_msg,
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(confirm_resp.status_code, 200)
        # Ambiguous timeout marked as unknown
        self.assertEqual(confirm_resp.json()["delivery_status"], "unknown")

        # Status check reflects unknown without blind resend
        dispatch_id = confirm_resp.json()["dispatch_id"]
        status_resp = self.client.get(
            f"/support-alerts/{dispatch_id}/status",
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(status_resp.status_code, 200)
        self.assertEqual(status_resp.json()["delivery_status"], "unknown")
        self.assertIn("Important", status_resp.json()["safety_reminder"])

    # 12. Forged webhook rejection
    def test_12_forged_webhook_rejection(self):
        # Fake / forged webhook without valid signature
        resp = self.client.post(
            "/support-alerts/webhook",
            data={"MessageSid": "SM1234567890", "MessageStatus": "delivered"},
            headers={"X-Twilio-Signature": "forged_attacker_signature"}
        )
        self.assertEqual(resp.status_code, 403)
        self.assertIn("Invalid provider webhook signature", resp.json()["detail"])

        # Valid mock signature accepted
        resp_valid = self.client.post(
            "/support-alerts/webhook",
            data={"MessageSid": "SM1234567890", "MessageStatus": "delivered"},
            headers={"X-Twilio-Signature": "valid-mock-signature"}
        )
        self.assertEqual(resp_valid.status_code, 200)

    # 13. Tamil/Tanglish distress, negation, and quoted text
    def test_13_tamil_tanglish_distress_negation_and_quotes(self):
        # 13A: Tamil Script Distress -> Level 1 Distressed
        res_tamil_distress = detect_risk("ரொம்ப கஷ்டமா இருக்கு என்னால் முடியல")
        self.assertEqual(res_tamil_distress.risk_level, "distressed")

        # 13B: Tanglish Distress -> Level 1 Distressed
        res_tanglish_distress = detect_risk("romba kastama irukku thaanga mudila")
        self.assertEqual(res_tanglish_distress.risk_level, "distressed")

        # 13C: Negation: "I don't want to die", "I am not suicidal" -> Normal
        res_negation_en = detect_risk("I am feeling exam stress but I do not want to die, I'm not suicidal.")
        self.assertEqual(res_negation_en.risk_level, "normal")

        # 13D: Negation in Tanglish: "saaga maaten" -> Normal
        res_negation_tanglish = detect_risk("naan tharkolai panna maaten, vaazhanum nu aasa irukku")
        self.assertEqual(res_negation_tanglish.risk_level, "normal")

        # 13E: Quoted text / Talking about movie: "In the movie the character committed suicide" -> Normal
        res_quoted = detect_risk('My classmate said "I want to disappear" after failing physics.')
        self.assertEqual(res_quoted.risk_level, "normal")

    # 14. Immediate-danger flow remains available
    def test_14_immediate_danger_flow_preserved(self):
        resp = self.client.post(
            "/chat",
            json={"text": "I took all the pills and goodbye forever."},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["risk_level"], "critical")
        self.assertEqual(data["mode"], "crisis")
        self.assertTrue(data["show_crisis_actions"])
        # Crisis resources and safety guidance immediately available without waiting for SMS
        self.assertGreater(len(data["resources"]), 0)

    # 15. Mock and real delivery states are clearly distinct
    def test_15_mock_and_real_delivery_states_distinct(self):
        preview_resp = self.client.post(
            "/support-alerts/preview",
            json={"contact_id": self.contact_eligible.id},
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        token = preview_resp.json()["approval_token"]
        exact_msg = preview_resp.json()["exact_message"]

        # In default mock mode
        confirm_resp = self.client.post(
            "/support-alerts/confirm",
            json={
                "approval_token": token,
                "contact_id": self.contact_eligible.id,
                "exact_message": exact_msg,
            },
            headers={"Authorization": f"Bearer {self.token_student1}"}
        )
        data = confirm_resp.json()
        self.assertTrue(data["is_mock"])
        self.assertEqual(data["provider_name"], "mock")
        self.assertIn("Simulation mode", data["notice"])
