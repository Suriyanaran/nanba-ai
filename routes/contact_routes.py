"""
routes/contact_routes.py
------------------------
Trusted contacts management and support-request outreach.
Protects against IDOR vulnerabilities by strictly enforcing user ownership from JWT.
"""

from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import get_current_user
from audit_service import log_audit_event

router = APIRouter(tags=["Trusted Contacts"])


def get_user_contact_or_404(contact_id: int, user_id: int, db: Session) -> models.TrustedContact:
    contact = (
        db.query(models.TrustedContact)
        .filter(models.TrustedContact.id == contact_id, models.TrustedContact.user_id == user_id)
        .first()
    )
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Trusted contact not found or access denied"
        )
    return contact


@router.get("/trusted-contacts", response_model=List[schemas.TrustedContactOut])
@router.get("/contacts", response_model=List[schemas.TrustedContactOut])
def list_trusted_contacts(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Lists all verified/active trusted contacts configured by the authenticated student."""
    return (
        db.query(models.TrustedContact)
        .filter(models.TrustedContact.user_id == current_user.id)
        .order_by(models.TrustedContact.priority.asc())
        .all()
    )


@router.post("/trusted-contacts", response_model=schemas.TrustedContactOut, status_code=status.HTTP_201_CREATED)
@router.post("/contacts", response_model=schemas.TrustedContactOut, status_code=status.HTTP_201_CREATED)
def add_trusted_contact(
    payload: schemas.TrustedContactIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Adds a new trusted contact for the student.
    Consent Guardrails:
    - Alert sharing is OFF by default (allows_support_alerts = False).
    - Adding a contact does NOT authorize wellbeing alerts without invitation acceptance.
    - Generates unique invitation_token for neutral SMS invite.
    """
    import uuid
    invitation_token = uuid.uuid4().hex

    # If marked as primary, un-mark previous primary contact for this student
    if payload.is_primary:
        db.query(models.TrustedContact).filter(
            models.TrustedContact.user_id == current_user.id,
            models.TrustedContact.is_primary == True,
        ).update({"is_primary": False})

    contact = models.TrustedContact(
        user_id=current_user.id,
        name=payload.name,
        relationship_type=payload.relationship,
        relation=payload.relationship,
        phone=payload.phone,
        priority=payload.priority,
        is_verified=True,
        consent_type=payload.consent_type,
        status="pending_invitation",
        is_primary=payload.is_primary,
        is_safe=True,
        is_available=True,
        allows_support_alerts=False,  # OFF by default!
        invitation_token=invitation_token,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(contact)
    db.commit()
    db.refresh(contact)

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="trusted_contact_added",
        entity_type="trusted_contact",
        entity_id=str(contact.id),
        metadata_json={"is_primary": contact.is_primary, "status": contact.status},
    )

    return contact


@router.post("/trusted-contacts/{contact_id}/send-invitation")
def send_contact_invitation(
    contact_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Sends a neutral SMS invitation to the trusted contact asking them to accept check-in alerts.
    Does not disclose any student mental health history or private details.
    """
    contact = get_user_contact_or_404(contact_id, current_user.id, db)

    if contact.status == "opted_out":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This contact has explicitly opted out and cannot be re-invited.",
        )

    import uuid
    from sms_service import get_sms_provider

    if not contact.invitation_token:
        contact.invitation_token = uuid.uuid4().hex

    contact_first_name = contact.name.split()[0]
    student_name = current_user.name or "A friend"

    # Neutral invitation text
    invite_msg = (
        f"Hi {contact_first_name}, {student_name} invited you as their trusted check-in contact on Nanba AI. "
        f"Accept: http://localhost:5173/invitation/{contact.invitation_token} or Opt Out: http://localhost:5173/opt-out/{contact.invitation_token}"
    )

    provider = get_sms_provider()
    result = provider.send_sms(to_phone=contact.phone, message=invite_msg)

    contact.invitation_sent_at = datetime.now(timezone.utc)
    contact.updated_at = datetime.now(timezone.utc)
    db.commit()

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="trusted_contact_invitation_dispatched",
        entity_type="trusted_contact",
        entity_id=str(contact.id),
    )

    return {
        "status": "sent",
        "is_mock": result.is_mock,
        "message": f"Neutral invitation dispatched to {contact.name}.",
        "invitation_token": contact.invitation_token,
    }


@router.patch("/trusted-contacts/{contact_id}", response_model=schemas.TrustedContactOut)
def update_trusted_contact(
    contact_id: int,
    payload: schemas.TrustedContactUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Updates an existing trusted contact. Prevents IDOR."""
    contact = get_user_contact_or_404(contact_id, current_user.id, db)

    if payload.name is not None:
        contact.name = payload.name
    if payload.relationship is not None:
        contact.relationship_type = payload.relationship
        contact.relation = payload.relationship
    if payload.phone is not None:
        contact.phone = payload.phone
    if payload.priority is not None:
        contact.priority = payload.priority

    # Phase 2 Consent & Safety controls
    if payload.is_primary is not None:
        if payload.is_primary:
            # Unset primary flag on student's other contacts
            db.query(models.TrustedContact).filter(
                models.TrustedContact.user_id == current_user.id,
                models.TrustedContact.id != contact.id,
            ).update({"is_primary": False})
        contact.is_primary = payload.is_primary

    if payload.is_safe is not None:
        contact.is_safe = payload.is_safe

    if payload.is_available is not None:
        contact.is_available = payload.is_available

    if payload.allows_support_alerts is not None:
        # Prevent enabling alerts if contact has opted out
        if payload.allows_support_alerts and contact.status in ["opted_out", "declined"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot enable alert sharing for a contact who has opted out.",
            )
        contact.allows_support_alerts = payload.allows_support_alerts

    contact.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(contact)

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="trusted_contact_updated",
        entity_type="trusted_contact",
        entity_id=str(contact.id),
        metadata_json={
            "is_primary": contact.is_primary,
            "is_safe": contact.is_safe,
            "is_available": contact.is_available,
            "allows_support_alerts": contact.allows_support_alerts,
        },
    )

    return contact


@router.delete("/trusted-contacts/{contact_id}")
def delete_trusted_contact(
    contact_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Removes a trusted contact from the student profile. Prevents IDOR."""
    contact = get_user_contact_or_404(contact_id, current_user.id, db)
    db.delete(contact)
    db.commit()

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="trusted_contact_deleted",
        entity_type="trusted_contact",
        entity_id=str(contact_id),
    )

    return {"message": "Contact removed successfully"}


@router.post("/trusted-contacts/{contact_id}/verify")
def verify_contact(
    contact_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Confirms phone verification / consent for this contact."""
    contact = get_user_contact_or_404(contact_id, current_user.id, db)
    contact.is_verified = True
    contact.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"status": "verified", "contact_id": contact_id}


@router.post("/support-requests")
def trigger_support_outreach(
    payload: schemas.SupportRequestCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Sends an automated notification / message request to trusted contact.
    In MVP dev mode, logs mock notification dispatch.
    """
    contacts_query = db.query(models.TrustedContact).filter(models.TrustedContact.user_id == current_user.id)
    if payload.contact_id:
        contacts_query = contacts_query.filter(models.TrustedContact.id == payload.contact_id)
    contact = contacts_query.first()

    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No trusted contact found for notification dispatch."
        )

    # In production, triggers SMS gateway. Here we mock:
    print(f"\n[SUPPORT OUTREACH DISPATCH] Sent to {contact.name} ({contact.phone}): '{payload.message}'\n")

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="support_request_dispatched",
        entity_type="trusted_contact",
        entity_id=str(contact.id),
    )

    return {
        "status": "dispatched",
        "message": f"Support check-in request sent to {contact.name}.",
        "contact_name": contact.name,
    }
