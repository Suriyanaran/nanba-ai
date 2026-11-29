"""
escalation_service.py
---------------------
Escalation and risk incident management for Nanba AI.

Handles time-bound risk events, deterministic safety escalation triggers,
and counselor acknowledgement/resolution workflows.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

import models
from audit_service import log_audit_event


def create_risk_event(
    db: Session,
    user_id: int,
    risk_level: str,
    trigger_type: str,
    confidence_band: str,
    action_taken: str,
    session_id: Optional[int] = None,
    message_id: Optional[str] = None,
) -> models.RiskEvent:
    """
    Creates a time-bound risk event record.
    Never marks user permanently with labels.
    """
    risk_event = models.RiskEvent(
        user_id=user_id,
        session_id=session_id,
        message_id=message_id,
        risk_level=risk_level,
        trigger_type=trigger_type,
        confidence_band=confidence_band,
        action_taken=action_taken,
        status="active",
        created_at=datetime.now(timezone.utc),
    )
    db.add(risk_event)
    db.commit()
    db.refresh(risk_event)

    log_audit_event(
        db=db,
        actor_type="system",
        actor_id="risk_engine",
        action="risk_event_created",
        entity_type="risk_event",
        entity_id=str(risk_event.id),
        metadata_json={
            "risk_level": risk_level,
            "trigger_type": trigger_type,
            "action_taken": action_taken,
            "session_id": session_id,
        },
    )

    return risk_event


def trigger_pilot_escalation(
    db: Session,
    user_id: int,
    risk_event: models.RiskEvent,
    destination_type: str = "counselor",
    destination_id: Optional[str] = "duty_counselor_desk",
) -> models.Escalation:
    """
    Dispatches a structured escalation record into the staff queue.
    """
    escalation = models.Escalation(
        user_id=user_id,
        risk_event_id=risk_event.id,
        destination_type=destination_type,
        destination_id=destination_id,
        status="pending",
        notification_attempts=1,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(escalation)
    db.commit()
    db.refresh(escalation)

    log_audit_event(
        db=db,
        actor_type="system",
        actor_id="escalation_service",
        action="escalation_dispatched",
        entity_type="escalation",
        entity_id=str(escalation.id),
        metadata_json={
            "risk_event_id": risk_event.id,
            "destination_type": destination_type,
            "risk_level": risk_event.risk_level,
        },
    )

    return escalation


def acknowledge_escalation(
    db: Session,
    escalation_id: int,
    reviewer_user_id: int,
) -> Optional[models.Escalation]:
    """Staff counselor acknowledges the escalation in the queue."""
    escalation = db.query(models.Escalation).filter(models.Escalation.id == escalation_id).first()
    if not escalation:
        return None

    escalation.status = "acknowledged"
    escalation.acknowledged_at = datetime.now(timezone.utc)
    escalation.updated_at = datetime.now(timezone.utc)

    if escalation.risk_event:
        escalation.risk_event.reviewed_by = reviewer_user_id
        escalation.risk_event.status = "acknowledged"

    db.commit()
    db.refresh(escalation)

    log_audit_event(
        db=db,
        actor_type="counselor",
        actor_id=str(reviewer_user_id),
        action="escalation_acknowledged",
        entity_type="escalation",
        entity_id=str(escalation.id),
    )

    return escalation


def resolve_risk_event(
    db: Session,
    risk_event_id: int,
    reviewer_user_id: int,
    outcome_summary: str,
) -> Optional[models.RiskEvent]:
    """Resolves a risk event with documented outcome notes."""
    risk_event = db.query(models.RiskEvent).filter(models.RiskEvent.id == risk_event_id).first()
    if not risk_event:
        return None

    risk_event.status = "resolved"
    risk_event.reviewed_by = reviewer_user_id
    risk_event.resolved_at = datetime.now(timezone.utc)

    # Mark associated escalations as resolved
    for esc in risk_event.escalations:
        esc.status = "resolved"
        esc.updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(risk_event)

    log_audit_event(
        db=db,
        actor_type="counselor",
        actor_id=str(reviewer_user_id),
        action="risk_event_resolved",
        entity_type="risk_event",
        entity_id=str(risk_event.id),
        metadata_json={"outcome_summary": outcome_summary},
    )

    return risk_event
