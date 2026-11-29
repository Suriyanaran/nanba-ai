"""
routes/alert_routes.py
----------------------
Trusted Support Alerts and Contact Consent/Opt-Out API routes for Nanba AI.

Security & Safety Guarantees:
1. Strict JWT authentication & object ownership on every student route (prevents IDOR).
2. Two-step approval flow: Preview -> Bound Approval Token -> Explicit Confirmation -> Send.
3. Cryptographic message & recipient binding (rejects altered text or changed recipients).
4. Unused approval TTL expiry (15 mins).
5. Contact safety & eligibility verification (blocks unaccepted, opted-out, unsafe, or unavailable contacts).
6. Idempotency protection to prevent duplicate sends on double-click/retry.
7. Webhook signature verification rejecting forged status updates.
8. Scoped short-lived contact invitation and acknowledgement without private chat disclosure.
9. Transparent distinction between Mock Simulation and Live Carrier SMS delivery.
"""

import os
import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Request, Header, BackgroundTasks
from sqlalchemy.orm import Session

from database import get_db, SessionLocal
import models
import schemas
from auth import get_current_user, SimpleRateLimiter, mask_phone
from sms_service import get_sms_provider, process_support_alert_dispatch
from audit_service import log_audit_event


def utcnow():
    return datetime.now(timezone.utc)


router = APIRouter(tags=["Trusted Support Alerts"])

# Rate limiters:
# - Alert dispatch: max 6 alerts per hour per user
# - Alert preview: max 20 previews per 10 minutes
# - Invitation responses: max 10 per 5 minutes per IP
alert_dispatch_limiter = SimpleRateLimiter(max_requests=6, window_seconds=3600)
alert_preview_limiter = SimpleRateLimiter(max_requests=20, window_seconds=600)
public_invitation_limiter = SimpleRateLimiter(max_requests=10, window_seconds=300)

# In-memory dismissal cooldown tracker per user: {user_id: timestamp}
STUDENT_DISMISSAL_COOLDOWNS: Dict[int, datetime] = {}


def hash_message(msg: str) -> str:
    """Computes SHA-256 hash of sanitized message string."""
    return hashlib.sha256(msg.strip().encode("utf-8")).hexdigest()


# ---------- 1. Alert Suggestion & Dismissal ----------

@router.post("/support-alerts/dismiss-prompt")
def dismiss_support_prompt(
    payload: schemas.DismissPromptRequest,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Records student dismissal of the support contact check-in prompt.
    Applies cooldown so the AI respects user agency without repeated badgering.
    """
    STUDENT_DISMISSAL_COOLDOWNS[current_user.id] = utcnow()

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="support_alert_prompt_dismissed",
        entity_type="user",
        entity_id=str(current_user.id),
        metadata_json={"session_id": payload.session_id, "reason": payload.reason},
    )

    return {
        "status": "dismissed",
        "message": "Suggestion dismissed. Nanba will not prompt you again for this check-in.",
        "cooldown_until": (utcnow() + timedelta(minutes=30)).isoformat(),
    }


# ---------- 2. Alert Preview & Approval Creation ----------

@router.post("/support-alerts/preview", response_model=schemas.SupportAlertPreviewResponse)
def create_support_alert_preview(
    payload: schemas.SupportAlertPreviewRequest,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Step 1 of Support Alert:
    Validates contact eligibility, constructs exact neutral message preview,
    and returns a bound approval token with 15-minute TTL.
    Does NOT dispatch any SMS.
    """
    client_ip = request.client.host if request.client else "unknown"
    if not alert_preview_limiter.is_allowed(f"{current_user.id}_{client_ip}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded for alert previews. Please wait a moment.",
        )

    # 1. Enforce object ownership (IDOR protection)
    contact = db.query(models.TrustedContact).filter(
        models.TrustedContact.id == payload.contact_id,
        models.TrustedContact.user_id == current_user.id,
    ).first()

    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trusted contact not found or access denied.",
        )

    # 2. Strict Contact Eligibility Checks
    if not contact.is_safe:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This contact is currently marked as unsafe. Please select an alternative contact.",
        )
    if not contact.is_available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This contact is currently marked as unavailable. Please select an alternative contact.",
        )
    if contact.status == "opted_out" or contact.status == "declined":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"This contact has opted out of notifications ({contact.opt_out_reason or 'Contact opted out'}). Alerts cannot be sent.",
        )
    if contact.status != "accepted":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This contact has not accepted your invitation yet. Support alerts can only be sent to accepted contacts.",
        )
    if not contact.allows_support_alerts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Wellbeing alert sharing is currently disabled for this contact. Enable it in your Trusted Contact settings first.",
        )

    # 3. Construct Neutral Message Template
    contact_first_name = contact.name.split()[0]
    student_display_name = current_user.name or "A friend"

    if payload.custom_message and payload.custom_message.strip():
        # Clean user-edited message, keeping length bounded
        exact_text = payload.custom_message.strip()[:320]
    else:
        # Standard neutral template
        exact_text = (
            f"Hi {contact_first_name}, {student_display_name} requested a check-in through Nanba AI. "
            f"If you're available, please call or message them."
        )

    # Security check: Ensure message never leaks diagnosis, raw chat, or stress levels
    lower_text = exact_text.lower()
    prohibited_alert_terms = ["diagnosed", "suicidal", "psychosis", "stress percentage", "bipolar", "schizophrenia"]
    for term in prohibited_alert_terms:
        if term in lower_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Support messages must remain neutral and supportive. Mention of '{term}' is not allowed in outgoing SMS.",
            )

    approval_token = uuid.uuid4().hex
    expires_at = utcnow() + timedelta(minutes=15)
    masked = mask_phone(contact.phone)

    approval = models.SupportAlertApproval(
        approval_token=approval_token,
        user_id=current_user.id,
        contact_id=contact.id,
        recipient_name=contact.name,
        recipient_phone=contact.phone,
        masked_phone=masked,
        exact_message=exact_text,
        message_hash=hash_message(exact_text),
        status="pending",
        expires_at=expires_at,
        created_at=utcnow(),
    )
    db.add(approval)
    db.commit()

    provider = get_sms_provider()

    return schemas.SupportAlertPreviewResponse(
        approval_token=approval_token,
        contact_id=contact.id,
        recipient_name=contact.name,
        recipient_phone_masked=masked,
        exact_message=exact_text,
        character_count=len(exact_text),
        expires_at=expires_at,
        is_mock=is_mock_provider(provider),
        warning="Sending will occur ONLY after you review and explicitly click confirm below. You may cancel at any time.",
    )


def is_mock_provider(provider) -> bool:
    from sms_service import MockSMSProvider
    return isinstance(provider, MockSMSProvider)


# ---------- 3. Alert Explicit Confirmation & Dispatch ----------

@router.post("/support-alerts/confirm", response_model=schemas.SupportAlertDispatchResponse)
def confirm_and_send_support_alert(
    payload: schemas.SupportAlertConfirmRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Step 2 of Support Alert:
    Requires explicit student confirmation.
    Binds and verifies:
    - User ownership
    - Valid non-expired approval token
    - Bound contact ID match
    - Exact message hash match (rejects altered text without re-approval)
    - Re-checks contact eligibility and opt-out state
    - Idempotency key protection
    Dispatches via configured provider and records delivery state.
    """
    client_ip = request.client.host if request.client else "unknown"
    if not alert_dispatch_limiter.is_allowed(f"{current_user.id}_{client_ip}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Alert rate limit exceeded (maximum 6 support alerts per hour).",
        )

    # 1. Fetch approval record bound to user
    approval = db.query(models.SupportAlertApproval).filter(
        models.SupportAlertApproval.approval_token == payload.approval_token,
        models.SupportAlertApproval.user_id == current_user.id,
    ).first()

    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid or expired approval token. Please generate a fresh preview.",
        )

    # 2. Check idempotency: if already confirmed with this idempotency key, return existing dispatch
    if payload.idempotency_key:
        existing_approval = db.query(models.SupportAlertApproval).filter(
            models.SupportAlertApproval.idempotency_key == payload.idempotency_key,
            models.SupportAlertApproval.user_id == current_user.id,
        ).first()
        if existing_approval and existing_approval.dispatches:
            existing_dispatch = existing_approval.dispatches[0]
            return schemas.SupportAlertDispatchResponse(
                dispatch_id=existing_dispatch.id,
                approval_id=existing_approval.id,
                delivery_status=existing_dispatch.delivery_status,  # type: ignore
                recipient_name=existing_approval.recipient_name,
                recipient_masked=existing_dispatch.recipient_masked,
                exact_message=existing_dispatch.exact_message,
                provider_name=existing_dispatch.provider_name,
                provider_message_id=existing_dispatch.provider_message_id,
                is_mock=existing_dispatch.is_mock,
                created_at=existing_dispatch.created_at,
                delivered_at=existing_dispatch.delivered_at,
                notice="Idempotent request: duplicate send prevented.",
            )

    # 3. Check approval status and expiration
    if approval.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Approval token is already {approval.status}. A fresh confirmation is required.",
        )

    now = utcnow()
    approval_expires_at = approval.expires_at
    if approval_expires_at.tzinfo is None:
        approval_expires_at = approval_expires_at.replace(tzinfo=timezone.utc)

    if approval_expires_at < now:
        approval.status = "expired"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The 15-minute confirmation window has expired. Please review and confirm a fresh alert.",
        )

    # 4. Strict Recipient & Message Integrity Verification
    if approval.contact_id != payload.contact_id:
        approval.status = "rejected"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Recipient contact was altered from the approved preview. Request rejected.",
        )

    incoming_hash = hash_message(payload.exact_message)
    if incoming_hash != approval.message_hash:
        approval.status = "rejected"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message content was modified after approval. You must review a fresh preview with the new text.",
        )

    # 5. Re-check contact state right before sending
    contact = approval.contact
    if not contact or contact.status != "accepted" or not contact.allows_support_alerts or not contact.is_safe or not contact.is_available:
        approval.status = "rejected"
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Contact is no longer eligible or has opted out. Alert aborted.",
        )

    # 6. Commit approval confirmation
    approval.status = "confirmed"
    approval.confirmed_at = now
    approval.idempotency_key = payload.idempotency_key

    provider = get_sms_provider()
    is_mock = is_mock_provider(provider)

    # 7. Create durable dispatch record
    dispatch = models.SupportAlertDispatch(
        approval_id=approval.id,
        user_id=current_user.id,
        contact_id=contact.id,
        session_id=payload.session_id,
        recipient_masked=approval.masked_phone,
        exact_message=approval.exact_message,
        provider_name="mock" if is_mock else "twilio",
        delivery_status="pending",
        is_mock=is_mock,
        created_at=now,
        updated_at=now,
    )
    db.add(dispatch)
    db.commit()
    db.refresh(dispatch)

    # 8. Process dispatch
    # Run synchronously in mock/testing or via worker
    process_support_alert_dispatch(dispatch.id, db)
    db.refresh(dispatch)

    # Reset suggestion cooldown for student since an alert was confirmed
    STUDENT_DISMISSAL_COOLDOWNS[current_user.id] = now

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="support_alert_explicitly_confirmed",
        entity_type="support_alert_dispatch",
        entity_id=str(dispatch.id),
        metadata_json={
            "recipient_masked": dispatch.recipient_masked,
            "is_mock": dispatch.is_mock,
            "delivery_status": dispatch.delivery_status,
        },
    )

    notice_text = (
        "Simulation mode: Alert recorded locally, carrier SMS simulated."
        if dispatch.is_mock else
        "Alert queued for carrier delivery via SMS gateway."
    )

    return schemas.SupportAlertDispatchResponse(
        dispatch_id=dispatch.id,
        approval_id=approval.id,
        delivery_status=dispatch.delivery_status,  # type: ignore
        recipient_name=approval.recipient_name,
        recipient_masked=dispatch.recipient_masked,
        exact_message=dispatch.exact_message,
        provider_name=dispatch.provider_name,
        provider_message_id=dispatch.provider_message_id,
        is_mock=dispatch.is_mock,
        created_at=dispatch.created_at,
        delivered_at=dispatch.delivered_at,
        notice=notice_text,
    )


# ---------- 4. Alert Delivery Status Tracking ----------

@router.get("/support-alerts/{dispatch_id}/status", response_model=schemas.SupportAlertStatusResponse)
def get_support_alert_status(
    dispatch_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Enforces object ownership. Returns granular, accurate delivery status.
    Reminds the user that SMS delivery does not guarantee immediate safety.
    """
    dispatch = db.query(models.SupportAlertDispatch).filter(
        models.SupportAlertDispatch.id == dispatch_id,
        models.SupportAlertDispatch.user_id == current_user.id,
    ).first()

    if not dispatch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Support alert dispatch record not found or access denied.",
        )

    return schemas.SupportAlertStatusResponse(
        dispatch_id=dispatch.id,
        delivery_status=dispatch.delivery_status,  # type: ignore
        is_mock=dispatch.is_mock,
        recipient_masked=dispatch.recipient_masked,
        provider_name=dispatch.provider_name,
        provider_message_id=dispatch.provider_message_id,
        error_message=dispatch.error_message,
        updated_at=dispatch.updated_at,
        delivered_at=dispatch.delivered_at,
        safety_reminder="Important: Delivered SMS is not proof of immediate human support. If you are in crisis, please dial 14416 or 112 immediately.",
    )


# ---------- 5. SMS Webhook Endpoint ----------

@router.post("/support-alerts/webhook")
async def provider_delivery_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Provider delivery callback webhook.
    Verifies webhook cryptographic signature to prevent forged delivery confirmations.
    """
    provider = get_sms_provider()

    # Read raw body & headers
    body_bytes = await request.body()
    form_params = {}
    try:
        form = await request.form()
        form_params = {k: str(v) for k, v in form.items()}
    except Exception:
        pass

    sig_header = request.headers.get("X-Twilio-Signature") or request.headers.get("X-Provider-Signature")
    req_url = str(request.url)

    # Verify signature
    is_valid = provider.verify_webhook_signature(
        payload_params=form_params,
        signature_header=sig_header,
        request_url=req_url,
    )

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid provider webhook signature. Webhook rejected.",
        )

    provider_msg_id, normalized_status = provider.parse_status_callback(form_params)

    if provider_msg_id:
        dispatch = db.query(models.SupportAlertDispatch).filter(
            models.SupportAlertDispatch.provider_message_id == provider_msg_id
        ).first()

        if dispatch:
            dispatch.delivery_status = normalized_status
            dispatch.updated_at = utcnow()
            if normalized_status == "delivered" and not dispatch.delivered_at:
                dispatch.delivered_at = utcnow()
            db.commit()

            log_audit_event(
                db=db,
                actor_type="system",
                actor_id="webhook",
                action="webhook_delivery_status_updated",
                entity_type="support_alert_dispatch",
                entity_id=str(dispatch.id),
                metadata_json={"new_status": normalized_status, "provider_msg_id": provider_msg_id},
            )

    return {"status": "processed"}


# ---------- 6. Public Contact Invitation & Opt-Out Endpoints ----------

@router.get("/contacts/invitation/{invitation_token}", response_model=schemas.ContactInvitationPublicView)
def view_contact_invitation(
    invitation_token: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Public, neutral invitation preview for contact.
    Does NOT require login, does NOT disclose private student mental health info or chat.
    """
    client_ip = request.client.host if request.client else "unknown"
    if not public_invitation_limiter.is_allowed(client_ip):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests.")

    contact = db.query(models.TrustedContact).filter(
        models.TrustedContact.invitation_token == invitation_token
    ).first()

    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation link is invalid or has expired.",
        )

    student = contact.user
    student_name = student.name or "A college student"

    return schemas.ContactInvitationPublicView(
        contact_name=contact.name,
        student_name=student_name,
        status=contact.status,
        allows_support_alerts=contact.allows_support_alerts,
        message_explanation=(
            f"{student_name} has designated you as a trusted check-in contact on Nanba AI. "
            "If accepted, you may occasionally receive a neutral SMS request asking you to call or message them. "
            "No private conversation history or diagnostic information is ever shared."
        ),
    )


@router.post("/contacts/invitation/{invitation_token}/respond")
def respond_to_contact_invitation(
    invitation_token: str,
    payload: schemas.ContactInvitationResponse,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Public endpoint for contact to Accept, Decline, or Opt Out.
    Immediately updates contact status and enforces consent bounds.
    """
    client_ip = request.client.host if request.client else "unknown"
    if not public_invitation_limiter.is_allowed(client_ip):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests.")

    contact = db.query(models.TrustedContact).filter(
        models.TrustedContact.invitation_token == invitation_token
    ).first()

    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invitation link is invalid or has expired.",
        )

    now = utcnow()
    contact.invitation_responded_at = now

    if payload.action == "accept":
        contact.status = "accepted"
        contact.allows_support_alerts = True
        msg = f"Thank you, {contact.name}. You are now confirmed as a trusted check-in contact."
    elif payload.action == "decline":
        contact.status = "declined"
        contact.allows_support_alerts = False
        contact.opt_out_reason = payload.opt_out_reason or "Declined invitation"
        msg = "You have declined this invitation. No alerts will be sent to your phone."
    elif payload.action == "opt_out":
        contact.status = "opted_out"
        contact.allows_support_alerts = False
        contact.opt_out_reason = payload.opt_out_reason or "Contact requested opt-out"
        msg = "You have successfully opted out. Your phone number is blocked from receiving Nanba AI alerts."
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

    contact.updated_at = now
    db.commit()

    log_audit_event(
        db=db,
        actor_type="system",
        actor_id="invitation_service",
        action="contact_invitation_response_recorded",
        entity_type="trusted_contact",
        entity_id=str(contact.id),
        metadata_json={"action": payload.action, "contact_id": contact.id},
    )

    return {
        "status": contact.status,
        "message": msg,
    }


@router.get("/contacts/opt-out/{invitation_token}")
def one_click_opt_out(
    invitation_token: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """One-click instant opt-out for trusted contact."""
    contact = db.query(models.TrustedContact).filter(
        models.TrustedContact.invitation_token == invitation_token
    ).first()

    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Opt-out link is invalid or expired.",
        )

    now = utcnow()
    contact.status = "opted_out"
    contact.allows_support_alerts = False
    contact.opt_out_reason = "Direct link opt-out"
    contact.invitation_responded_at = now
    contact.updated_at = now
    db.commit()

    return {
        "status": "opted_out",
        "message": f"Contact {contact.name} has been successfully opted out. No check-in alerts will be dispatched to this number.",
    }
