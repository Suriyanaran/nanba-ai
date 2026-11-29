"""
routes/staff_routes.py
----------------------
Staff and counselor escalation queue routes.
Accessible only to users with role 'counselor' or 'admin'.
Masks student phones for privacy where possible.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import require_role, mask_phone
from escalation_service import acknowledge_escalation, resolve_risk_event
from complaint_service import update_complaint_status

router = APIRouter(prefix="/staff", tags=["Staff & Counselor Queue"])


@router.get("/queue", response_model=schemas.StaffQueueSummary)
def get_staff_queue_summary(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role(["counselor", "admin"])),
):
    """
    Returns an overview of active triage items:
    pending escalations, unresolved risk events, and urgent complaints.
    """
    pending_escalations = (
        db.query(models.Escalation)
        .filter(models.Escalation.status == "pending")
        .order_by(models.Escalation.created_at.desc())
        .all()
    )

    active_risk_events = (
        db.query(models.RiskEvent)
        .filter(models.RiskEvent.status.in_(["active", "under_review", "acknowledged"]))
        .order_by(models.RiskEvent.created_at.desc())
        .limit(20)
        .all()
    )

    urgent_complaints = (
        db.query(models.Complaint)
        .filter(models.Complaint.status != "resolved")
        .order_by(models.Complaint.immediate_danger.desc(), models.Complaint.created_at.desc())
        .limit(20)
        .all()
    )

    # Format risk events with masked phone numbers
    formatted_risk_events = []
    for re in active_risk_events:
        phone_masked = mask_phone(re.user.phone) if re.user else "Unknown"
        re_dict = schemas.RiskEventOut.model_validate(re)
        re_dict.masked_user_phone = phone_masked
        formatted_risk_events.append(re_dict)

    return schemas.StaffQueueSummary(
        pending_escalations=len(pending_escalations),
        active_risk_events=len(active_risk_events),
        open_complaints=len(urgent_complaints),
        escalations=[schemas.EscalationOut.model_validate(e) for e in pending_escalations],
        recent_risk_events=formatted_risk_events,
        urgent_complaints=[schemas.ComplaintOut.model_validate(c) for c in urgent_complaints],
    )


@router.get("/risk-events", response_model=List[schemas.RiskEventOut])
def list_risk_events(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role(["counselor", "admin"])),
):
    """Lists time-bound risk events with masked student phones."""
    query = db.query(models.RiskEvent)
    if status_filter:
        query = query.filter(models.RiskEvent.status == status_filter)

    events = query.order_by(models.RiskEvent.created_at.desc()).all()
    out = []
    for ev in events:
        item = schemas.RiskEventOut.model_validate(ev)
        item.masked_user_phone = mask_phone(ev.user.phone) if ev.user else "****"
        out.append(item)
    return out


@router.get("/complaints", response_model=List[schemas.ComplaintOut])
def list_all_complaints(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role(["counselor", "admin"])),
):
    """Lists all complaints across students for staff triage."""
    return (
        db.query(models.Complaint)
        .order_by(models.Complaint.immediate_danger.desc(), models.Complaint.created_at.desc())
        .all()
    )


@router.post("/risk-events/{event_id}/acknowledge")
def acknowledge_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role(["counselor", "admin"])),
):
    """Counselor marks a risk event as acknowledged in their active queue."""
    risk_event = db.query(models.RiskEvent).filter(models.RiskEvent.id == event_id).first()
    if not risk_event:
        raise HTTPException(status_code=404, detail="Risk event not found")

    risk_event.reviewed_by = current_user.id
    risk_event.status = "acknowledged"

    # Also acknowledge any associated escalations
    for esc in risk_event.escalations:
        esc.status = "acknowledged"

    db.commit()
    db.refresh(risk_event)
    return {"status": "acknowledged", "event_id": event_id, "reviewed_by": current_user.id}


@router.post("/risk-events/{event_id}/resolve")
def resolve_event(
    event_id: int,
    payload: schemas.RiskResolveRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role(["counselor", "admin"])),
):
    """
    Counselor marks risk event as resolved after human verification
    and documenting outcome notes.
    """
    event = resolve_risk_event(
        db=db,
        risk_event_id=event_id,
        reviewer_user_id=current_user.id,
        outcome_summary=payload.outcome_summary,
    )
    if not event:
        raise HTTPException(status_code=404, detail="Risk event not found")
    return {"status": "resolved", "event_id": event_id, "outcome_summary": payload.outcome_summary}


@router.post("/complaints/{complaint_id}/assign")
def assign_complaint(
    complaint_id: int,
    payload: schemas.ComplaintAssignRequest if hasattr(schemas, "ComplaintAssignRequest") else schemas.ComplaintStatusUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role(["counselor", "admin"])),
):
    """Assigns complaint to a counselor."""
    complaint = update_complaint_status(
        db=db,
        complaint_id=complaint_id,
        status="assigned",
        actor_id=current_user.id,
        assigned_to=payload.assigned_to,
    )
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    return complaint
