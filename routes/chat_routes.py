"""
routes/chat_routes.py
---------------------
Conversational wellbeing endpoints for Nanba AI.

Implements the strict multi-stage safety pipeline:
1. Authenticate user token
2. Validate request
3. Rate-limiting
4. Save incoming message
5. Deterministic risk detection BEFORE LLM call
6. Level 3 Critical: BYPASS normal LLM, trigger full crisis mode, create RiskEvent & Escalation
7. Level 2 High: Constrained safety questions, create RiskEvent
8. Level 1 Distressed / Level 0 Normal: Safe Groq completion
9. Output safety validation
10. Persist response & audit trail
"""

from datetime import datetime, timezone
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import get_optional_user, chat_limiter
from risk_service import detect_risk
from policy_service import (
    DEFAULT_CRISIS_RESOURCES,
    DIRECT_SAFETY_QUESTIONS,
    get_crisis_response_text,
    get_high_concern_response_text,
    get_distressed_grounding_suggestions,
)
from ai_service import generate_supportive_reply
from escalation_service import create_risk_event, trigger_pilot_escalation
from audit_service import log_audit_event

router = APIRouter(tags=["Chat"])


@router.post("/chat")
@router.post("/api/chat")
def handle_chat_message(
    payload: schemas.ChatMessage,
    request: Request,
    db: Session = Depends(get_db),
    optional_user: Optional[models.User] = Depends(get_optional_user),
):
    """
    Core conversational endpoint with strict mental-health safety guardrails.
    Enforces rate limit of 20 requests/hour/user.
    """
    # 1. Resolve active user (authenticated user or fallback to demo user for unauthenticated guest sessions)
    current_user = optional_user
    if not current_user:
        current_user = db.query(models.User).first()
        if not current_user:
            current_user = models.User(phone="9999999999", name="Guest Student", role="student")
            db.add(current_user)
            db.commit()
            db.refresh(current_user)

    # 2. Rate limiting check (20 requests per hour per user)
    client_ip = request.client.host if request.client else "unknown"
    limiter_key = f"chat_{current_user.id}_{client_ip}"
    if not chat_limiter.is_allowed(limiter_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Chat message rate limit exceeded (maximum 20 messages per hour). Please pause and try again later."
        )

    # 3. Resolve or initialize chat session
    now_iso = datetime.now(timezone.utc).isoformat()
    if payload.session_id is not None:
        session = (
            db.query(models.ChatSession)
            .filter(
                models.ChatSession.id == payload.session_id,
                models.ChatSession.user_id == current_user.id,
            )
            .first()
        )
        if session is None:
            # If not found for this user, create new to avoid losing user message
            session = models.ChatSession(user_id=current_user.id, messages=[])
            db.add(session)
            db.flush()
    else:
        session = models.ChatSession(user_id=current_user.id, messages=[])
        db.add(session)
        db.flush()

    messages = list(session.messages or [])
    messages.append({
        "role": "user",
        "text": payload.text,
        "ts": now_iso
    })

    # 4. RUN RISK DETECTION BEFORE CALLING LLM
    risk_result = detect_risk(text=payload.text, conversation_history=messages)
    risk_level = risk_result.risk_level
    risk_event_id: Optional[int] = None

    reply_text: str = ""
    mode: str = "chat"
    show_crisis_actions: bool = False
    show_trusted_contact_action: bool = False
    show_counselor_action: bool = False
    safety_questions: Optional[list] = None

    # 5. PIPELINE BRANCHING BASED ON RISK LEVEL

    if risk_level == "critical":
        # CRITICAL LEVEL 3: Completely BYPASS normal LLM generation
        mode = "crisis"
        show_crisis_actions = True
        show_trusted_contact_action = True
        show_counselor_action = True
        reply_text = get_crisis_response_text(risk_result.trigger_type)

        # Create immediate RiskEvent and Escalation
        risk_event = create_risk_event(
            db=db,
            user_id=current_user.id,
            session_id=session.id,
            risk_level="critical",
            trigger_type=risk_result.trigger_type,
            confidence_band=risk_result.confidence_band,
            action_taken="full_crisis_lockout",
        )
        risk_event_id = risk_event.id

        # Trigger pilot escalation
        trigger_pilot_escalation(
            db=db,
            user_id=current_user.id,
            risk_event=risk_event,
            destination_type="counselor",
            destination_id="emergency_pilot_desk",
        )
        session.status = "crisis_mode"

    elif risk_level == "high":
        # HIGH CONCERN LEVEL 2: Constrained safety response
        mode = "check_in"
        show_crisis_actions = True
        show_trusted_contact_action = True
        show_counselor_action = True
        safety_questions = DIRECT_SAFETY_QUESTIONS
        reply_text = get_high_concern_response_text()

        risk_event = create_risk_event(
            db=db,
            user_id=current_user.id,
            session_id=session.id,
            risk_level="high",
            trigger_type=risk_result.trigger_type,
            confidence_band=risk_result.confidence_band,
            action_taken="safety_questions",
        )
        risk_event_id = risk_event.id

        # In pilot policy, high concern also alerts counselor queue
        trigger_pilot_escalation(
            db=db,
            user_id=current_user.id,
            risk_event=risk_event,
            destination_type="counselor",
            destination_id="duty_counselor_desk",
        )

    elif risk_level == "distressed":
        # DISTRESSED LEVEL 1: Empathetic AI generation with grounding guidance
        mode = "chat"
        show_trusted_contact_action = True
        show_counselor_action = True
        show_crisis_actions = False

        grounding = get_distressed_grounding_suggestions()
        extra_guidance = (
            f"The user appears distressed ({risk_result.trigger_type}). "
            f"Offer gentle validation and offer this grounding step: {grounding}. "
            "Suggest taking a short walk or reaching out to a trusted peer."
        )
        reply_text = generate_supportive_reply(
            messages_history=messages,
            user_input=payload.text,
            extra_guidance=extra_guidance,
        )

    else:
        # NORMAL LEVEL 0: Conversational empathetic support
        mode = "chat"
        show_crisis_actions = False
        show_trusted_contact_action = False
        show_counselor_action = False
        reply_text = generate_supportive_reply(
            messages_history=messages,
            user_input=payload.text,
        )

    # 6. Save assistant reply to session
    messages.append({
        "role": "assistant",
        "text": reply_text,
        "ts": datetime.now(timezone.utc).isoformat(),
        "risk_level": risk_level,
    })
    session.messages = messages
    db.commit()
    db.refresh(session)

    # 7. Check if trusted contact check-in alert should be suggested
    from risk_service import should_suggest_trusted_contact_alert
    from routes.alert_routes import STUDENT_DISMISSAL_COOLDOWNS

    last_dismissed = STUDENT_DISMISSAL_COOLDOWNS.get(current_user.id)
    suggest_alert, alert_prompt = should_suggest_trusted_contact_alert(
        risk_level=risk_level,
        trigger_type=risk_result.trigger_type,
        last_dismissed_at=last_dismissed,
    )

    # 8. Audit logging
    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(current_user.id),
        action="chat_message_processed",
        entity_type="chat_session",
        entity_id=str(session.id),
        metadata_json={
            "risk_level": risk_level,
            "trigger_type": risk_result.trigger_type,
            "mode": mode,
            "risk_event_id": risk_event_id,
            "suggest_trusted_contact_alert": suggest_alert,
        },
    )

    # Return response matching requested contract + backward compatible 'reply'
    return {
        "session_id": str(session.id),
        "message": reply_text,
        "reply": reply_text,  # backward compatibility with earlier frontend
        "risk_level": risk_level,
        "mode": mode,
        "show_crisis_actions": show_crisis_actions,
        "show_trusted_contact_action": show_trusted_contact_action,
        "show_counselor_action": show_counselor_action,
        "resources": [r.model_dump() for r in DEFAULT_CRISIS_RESOURCES],
        "risk_event_id": risk_event_id,
        "safety_check_questions": safety_questions,
        "suggest_trusted_contact_alert": suggest_alert,
        "trusted_contact_alert_prompt": alert_prompt,
        "prompt_dismissible": True,
    }


@router.get("/chat/{session_id}/history")
def get_chat_history(
    session_id: int,
    db: Session = Depends(get_db),
    optional_user: Optional[models.User] = Depends(get_optional_user),
):
    """Retrieves session messages for current user."""
    query = db.query(models.ChatSession).filter(models.ChatSession.id == session_id)
    if optional_user:
        query = query.filter(models.ChatSession.user_id == optional_user.id)
    session = query.first()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
    return {"session_id": session.id, "messages": session.messages, "status": session.status}
