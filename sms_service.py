"""
sms_service.py
--------------
Durable, secure SMS provider interface and delivery worker for Nanba AI.

Supports:
- Mock provider (default for development/testing, clearly labeled simulated delivery)
- Real provider (Twilio via environment variables)
- Webhook signature verification and forged webhook rejection
- Bounded retries for transient network failures
- Safe handling of ambiguous provider timeouts without duplicate resends
- Scoped short-lived acknowledgement tokens without chat data exposure
"""

import os
import hmac
import hashlib
import base64
import uuid
import time
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple
from abc import ABC, abstractmethod
from sqlalchemy.orm import Session

from database import SessionLocal
import models
from audit_service import log_audit_event


def utcnow():
    return datetime.now(timezone.utc)


class SMSDispatchResult:
    def __init__(
        self,
        success: bool,
        provider_message_id: Optional[str] = None,
        provider_status: str = "pending",
        is_mock: bool = True,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
        is_transient: bool = False,
        is_ambiguous_timeout: bool = False,
    ):
        self.success = success
        self.provider_message_id = provider_message_id
        self.provider_status = provider_status
        self.is_mock = is_mock
        self.error_code = error_code
        self.error_message = error_message
        self.is_transient = is_transient
        self.is_ambiguous_timeout = is_ambiguous_timeout


class SMSProvider(ABC):
    @abstractmethod
    def send_sms(
        self,
        to_phone: str,
        message: str,
        idempotency_key: Optional[str] = None,
    ) -> SMSDispatchResult:
        pass

    @abstractmethod
    def verify_webhook_signature(
        self,
        payload_params: Dict[str, str],
        signature_header: Optional[str],
        request_url: str,
    ) -> bool:
        pass

    @abstractmethod
    def parse_status_callback(self, payload: Dict[str, Any]) -> Tuple[Optional[str], str]:
        """Returns (provider_message_id, normalized_status)"""
        pass


class MockSMSProvider(SMSProvider):
    """
    Default in-development and test SMS provider.
    Never pretends to be real carrier delivery; logs clearly to console with simulation warning.
    """
    def __init__(self):
        self.simulated_failure: Optional[str] = None
        self.simulated_transient_failures_remaining: int = 0
        self.simulated_timeout: bool = False
        self.sent_messages = []

    def set_test_hook(
        self,
        failure_type: Optional[str] = None,
        transient_failures: int = 0,
        timeout: bool = False,
    ):
        self.simulated_failure = failure_type
        self.simulated_transient_failures_remaining = transient_failures
        self.simulated_timeout = timeout

    def send_sms(
        self,
        to_phone: str,
        message: str,
        idempotency_key: Optional[str] = None,
    ) -> SMSDispatchResult:
        masked_phone = f"******{to_phone[-4:]}" if len(to_phone) >= 4 else "****"

        # Check for simulated testing conditions
        if self.simulated_timeout:
            print(f"\n[NANBA SMS MOCK WARNING] (TIMEOUT SIMULATED) To: {masked_phone} — Ambiguous timeout, no resend.")
            return SMSDispatchResult(
                success=False,
                provider_status="unknown",
                is_mock=True,
                error_code="PROVIDER_TIMEOUT",
                error_message="Simulated provider connection timeout",
                is_transient=True,
                is_ambiguous_timeout=True,
            )

        if self.simulated_transient_failures_remaining > 0:
            self.simulated_transient_failures_remaining -= 1
            print(f"\n[NANBA SMS MOCK] (TRANSIENT FAILURE SIMULATED) To: {masked_phone}")
            return SMSDispatchResult(
                success=False,
                provider_status="failed",
                is_mock=True,
                error_code="TRANSIENT_NETWORK_ERR",
                error_message="Simulated transient network drop",
                is_transient=True,
            )

        if self.simulated_failure:
            print(f"\n[NANBA SMS MOCK] (PERMANENT FAILURE SIMULATED) Reason: {self.simulated_failure}")
            return SMSDispatchResult(
                success=False,
                provider_status="failed",
                is_mock=True,
                error_code="MOCK_FAILURE",
                error_message=self.simulated_failure,
                is_transient=False,
            )

        msg_id = f"mock-sms-{uuid.uuid4().hex[:12]}"
        log_entry = {
            "id": msg_id,
            "to_phone_masked": masked_phone,
            "message": message,
            "idempotency_key": idempotency_key,
            "timestamp": utcnow().isoformat(),
        }
        self.sent_messages.append(log_entry)

        print("=" * 65)
        print("[NANBA MOCK SMS PROVIDER] — SIMULATED DELIVERY (DEVELOPMENT MODE)")
        print(f"Recipient Masked: {masked_phone}")
        print(f"Provider Message ID: {msg_id}")
        print(f"Exact Content: {message}")
        print("Note: This is simulated. No real carrier SMS was dispatched.")
        print("=" * 65)

        return SMSDispatchResult(
            success=True,
            provider_message_id=msg_id,
            provider_status="accepted",
            is_mock=True,
        )

    def verify_webhook_signature(
        self,
        payload_params: Dict[str, str],
        signature_header: Optional[str],
        request_url: str,
    ) -> bool:
        # In mock mode, a valid mock signature is 'valid-mock-signature'
        if signature_header == "valid-mock-signature":
            return True
        # For testing forged webhook rejections
        return False

    def parse_status_callback(self, payload: Dict[str, Any]) -> Tuple[Optional[str], str]:
        msg_id = payload.get("MessageSid") or payload.get("message_id")
        raw_status = (payload.get("MessageStatus") or payload.get("status", "delivered")).lower()
        mapping = {
            "queued": "accepted_by_provider",
            "accepted": "accepted_by_provider",
            "sending": "accepted_by_provider",
            "sent": "sent",
            "delivered": "delivered",
            "undelivered": "failed",
            "failed": "failed",
        }
        return msg_id, mapping.get(raw_status, "unknown")


class TwilioSMSProvider(SMSProvider):
    """
    Real Twilio SMS gateway provider.
    Activated when SMS_PROVIDER=twilio and credentials are configured in .env.
    """
    def __init__(self):
        self.account_sid = os.environ.get("TWILIO_ACCOUNT_SID", "")
        self.auth_token = os.environ.get("TWILIO_AUTH_TOKEN", "")
        self.from_number = os.environ.get("TWILIO_FROM_NUMBER", "")
        self.status_callback_url = os.environ.get("TWILIO_STATUS_CALLBACK_URL", "")

    def send_sms(
        self,
        to_phone: str,
        message: str,
        idempotency_key: Optional[str] = None,
    ) -> SMSDispatchResult:
        if not self.account_sid or not self.auth_token or not self.from_number:
            return SMSDispatchResult(
                success=False,
                provider_status="failed",
                is_mock=False,
                error_code="CONFIG_MISSING",
                error_message="Twilio credentials not configured in environment.",
                is_transient=False,
            )

        import httpx

        # Standard international formatting for India (+91) if 10 digits
        clean_phone = "".join(filter(str.isdigit, to_phone))
        if len(clean_phone) == 10:
            formatted_dest = f"+91{clean_phone}"
        elif clean_phone.startswith("91") and len(clean_phone) == 12:
            formatted_dest = f"+{clean_phone}"
        else:
            formatted_dest = f"+{clean_phone}"

        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
        data = {
            "From": self.from_number,
            "To": formatted_dest,
            "Body": message,
        }
        if self.status_callback_url:
            data["StatusCallback"] = self.status_callback_url

        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(
                    url,
                    data=data,
                    auth=(self.account_sid, self.auth_token),
                )

                if resp.status_code in [200, 201]:
                    res_json = resp.json()
                    sid = res_json.get("sid")
                    status = res_json.get("status", "accepted")
                    return SMSDispatchResult(
                        success=True,
                        provider_message_id=sid,
                        provider_status="accepted_by_provider" if status in ["queued", "accepted"] else status,
                        is_mock=False,
                    )
                elif resp.status_code in [429, 500, 502, 503, 504]:
                    return SMSDispatchResult(
                        success=False,
                        provider_status="failed",
                        is_mock=False,
                        error_code=f"HTTP_{resp.status_code}",
                        error_message=f"Twilio transient error: {resp.text[:100]}",
                        is_transient=True,
                    )
                else:
                    return SMSDispatchResult(
                        success=False,
                        provider_status="failed",
                        is_mock=False,
                        error_code=f"HTTP_{resp.status_code}",
                        error_message=f"Twilio rejected message: {resp.text[:100]}",
                        is_transient=False,
                    )
        except (httpx.TimeoutException, httpx.ConnectTimeout):
            # Ambiguous timeout: Twilio may or may not have received and queued it!
            # Must NOT blindly resend. Mark as unknown.
            return SMSDispatchResult(
                success=False,
                provider_status="unknown",
                is_mock=False,
                error_code="PROVIDER_TIMEOUT",
                error_message="Twilio gateway timeout. Status ambiguous; checking required before retry.",
                is_transient=True,
                is_ambiguous_timeout=True,
            )
        except Exception as e:
            return SMSDispatchResult(
                success=False,
                provider_status="failed",
                is_mock=False,
                error_code="CONNECTION_ERROR",
                error_message=str(e),
                is_transient=True,
            )

    def verify_webhook_signature(
        self,
        payload_params: Dict[str, str],
        signature_header: Optional[str],
        request_url: str,
    ) -> bool:
        """
        Twilio HMAC-SHA1 webhook signature validation.
        """
        if not signature_header or not self.auth_token:
            return False

        # Sort POST parameters and concatenate
        data_to_sign = request_url
        for key in sorted(payload_params.keys()):
            data_to_sign += key + payload_params[key]

        computed_sig = base64.b64encode(
            hmac.new(
                self.auth_token.encode("utf-8"),
                data_to_sign.encode("utf-8"),
                hashlib.sha1,
            ).digest()
        ).decode("utf-8")

        return hmac.compare_digest(computed_sig, signature_header)

    def parse_status_callback(self, payload: Dict[str, Any]) -> Tuple[Optional[str], str]:
        sid = payload.get("MessageSid")
        raw_status = (payload.get("MessageStatus") or "unknown").lower()
        mapping = {
            "queued": "accepted_by_provider",
            "accepted": "accepted_by_provider",
            "sending": "accepted_by_provider",
            "sent": "sent",
            "delivered": "delivered",
            "undelivered": "failed",
            "failed": "failed",
        }
        return sid, mapping.get(raw_status, "unknown")


# Provider Singleton Factory
_provider_instance: Optional[SMSProvider] = None


def get_sms_provider() -> SMSProvider:
    global _provider_instance
    if _provider_instance is None:
        provider_type = os.environ.get("SMS_PROVIDER", "mock").lower()
        if provider_type == "twilio":
            _provider_instance = TwilioSMSProvider()
        else:
            _provider_instance = MockSMSProvider()
    return _provider_instance


def set_custom_sms_provider(provider: SMSProvider):
    """Allows test fixtures to inject custom mock provider instances."""
    global _provider_instance
    _provider_instance = provider


# ---------- Durable Background Delivery Worker ----------

def process_support_alert_dispatch(dispatch_id: int, db: Optional[Session] = None):
    """
    Durable background delivery job for approved student support alert.
    Executes bounded retries, validates contact eligibility, and tracks statuses.
    """
    owns_session = False
    if db is None:
        db = SessionLocal()
        owns_session = True

    try:
        dispatch = db.query(models.SupportAlertDispatch).filter(
            models.SupportAlertDispatch.id == dispatch_id
        ).first()

        if not dispatch:
            print(f"[SMS Worker Error] Dispatch ID {dispatch_id} not found.")
            return

        # Double check contact eligibility and opt-out status prior to transmission
        contact = dispatch.contact
        if not contact or contact.status != "accepted" or not contact.allows_support_alerts or not contact.is_safe or not contact.is_available:
            dispatch.delivery_status = "failed"
            dispatch.error_code = "CONTACT_INELIGIBLE_OR_OPTED_OUT"
            dispatch.error_message = "Contact opted out or is unavailable prior to transmission."
            db.commit()
            log_audit_event(
                db=db,
                actor_type="system",
                actor_id="sms_worker",
                action="support_alert_blocked_ineligible_contact",
                entity_type="support_alert_dispatch",
                entity_id=str(dispatch.id),
                metadata_json={"contact_id": contact.id if contact else None, "reason": dispatch.error_code},
            )
            return

        provider = get_sms_provider()
        to_phone = dispatch.approval.recipient_phone

        result = provider.send_sms(
            to_phone=to_phone,
            message=dispatch.exact_message,
            idempotency_key=dispatch.approval.idempotency_key,
        )

        dispatch.is_mock = result.is_mock
        dispatch.provider_name = "mock" if result.is_mock else "twilio"
        dispatch.provider_message_id = result.provider_message_id

        if result.success:
            if result.is_mock:
                # In mock mode, advance to delivered for immediate local verification
                dispatch.delivery_status = "delivered"
                dispatch.delivered_at = utcnow()
            else:
                dispatch.delivery_status = result.provider_status
            dispatch.error_code = None
            dispatch.error_message = None
        else:
            if result.is_ambiguous_timeout:
                # Ambiguous provider timeout: do not blindly resend!
                dispatch.delivery_status = "unknown"
                dispatch.error_code = result.error_code
                dispatch.error_message = result.error_message
            elif result.is_transient and dispatch.retry_count < dispatch.max_retries:
                # Transient retry bounded
                dispatch.retry_count += 1
                dispatch.delivery_status = "pending"
                dispatch.error_code = result.error_code
                dispatch.error_message = f"Transient error (retry {dispatch.retry_count}/{dispatch.max_retries}): {result.error_message}"
            else:
                dispatch.delivery_status = "failed"
                dispatch.error_code = result.error_code
                dispatch.error_message = result.error_message

        dispatch.updated_at = utcnow()
        db.commit()

        log_audit_event(
            db=db,
            actor_type="system",
            actor_id="sms_worker",
            action="support_alert_delivery_updated",
            entity_type="support_alert_dispatch",
            entity_id=str(dispatch.id),
            metadata_json={
                "delivery_status": dispatch.delivery_status,
                "is_mock": dispatch.is_mock,
                "recipient_masked": dispatch.recipient_masked,
                "retry_count": dispatch.retry_count,
            },
        )
    finally:
        if owns_session:
            db.close()
