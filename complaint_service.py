"""
complaint_service.py
--------------------
Grievance and complaint management service for Nanba AI.
Ensures student confidentiality while prioritizing immediate safety triage.
"""

from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy.orm import Session

import models
from audit_service import log_audit_event


def create_complaint(
    db: Session,
    user_id: int,
    category: str,
    description: str,
    confidentiality_requested: bool = True,
    immediate_danger: bool = False,
    anonymous: bool = False,
) -> models.Complaint:
    """Creates a new complaint entry and logs audit trail."""
    complaint = models.Complaint(
        user_id=user_id,
        category=category,
        description=description,
        confidentiality_requested=confidentiality_requested,
        immediate_danger=immediate_danger,
        anonymous=anonymous,
        status="open",
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(complaint)
    db.commit()
    db.refresh(complaint)

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(user_id),
        action="complaint_filed",
        entity_type="complaint",
        entity_id=str(complaint.id),
        metadata_json={
            "category": category,
            "immediate_danger": immediate_danger,
            "confidentiality_requested": confidentiality_requested,
        },
    )

    return complaint


def update_complaint_status(
    db: Session,
    complaint_id: int,
    status: str,
    actor_id: int,
    assigned_to: Optional[int] = None,
) -> Optional[models.Complaint]:
    """Updates complaint triage status and optionally assigns staff."""
    complaint = db.query(models.Complaint).filter(models.Complaint.id == complaint_id).first()
    if not complaint:
        return None

    complaint.status = status
    complaint.updated_at = datetime.now(timezone.utc)
    if assigned_to is not None:
        complaint.assigned_to = assigned_to

    if status == "resolved":
        complaint.resolved_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(complaint)

    log_audit_event(
        db=db,
        actor_type="staff",
        actor_id=str(actor_id),
        action="complaint_status_updated",
        entity_type="complaint",
        entity_id=str(complaint.id),
        metadata_json={"new_status": status, "assigned_to": assigned_to},
    )

    return complaint
