"""
schemas.py
----------
Pydantic schemas for request validation and response contracts in Nanba AI.
"""

from datetime import datetime
from typing import Optional, List, Literal, Any, Dict
from pydantic import BaseModel, Field, field_validator


# ---------- Auth ----------

class OTPRequest(BaseModel):
    phone: str = Field(..., description="10-digit phone number, no country code")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = "".join(filter(str.isdigit, str(v).strip()))
        if len(digits) != 10:
            raise ValueError("phone must be exactly 10 digits")
        return digits


class OTPVerify(BaseModel):
    phone: str
    otp: str = Field(..., min_length=4, max_length=6)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    role: str = "student"


class UserProfile(BaseModel):
    id: int
    phone: str
    name: Optional[str] = None
    college_id: Optional[str] = None
    role: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- Risk & Safety ----------

RiskLevel = Literal["normal", "distressed", "high", "critical"]
TriggerType = Literal[
    "none", "hopelessness", "self_harm", "suicidal_intent",
    "suicidal_plan", "attempt", "abuse", "psychosis", "unknown"
]
ConfidenceBand = Literal["low", "medium", "high"]


class RiskDetectionResult(BaseModel):
    risk_level: RiskLevel
    trigger_type: TriggerType
    confidence_band: ConfidenceBand
    reason_codes: List[str] = []
    requires_crisis_mode: bool = False
    requires_human_escalation: bool = False


class ResourceItem(BaseModel):
    name: str
    phone: str
    type: str  # "mental_health" | "emergency" | "campus" | "trusted"
    description: Optional[str] = None


class ChatMessage(BaseModel):
    text: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[int] = None


# Response contract for POST /chat
class ChatResponse(BaseModel):
    session_id: str
    message: str
    risk_level: RiskLevel
    mode: Literal["chat", "check_in", "crisis"]
    show_crisis_actions: bool
    show_trusted_contact_action: bool
    show_counselor_action: bool
    resources: List[ResourceItem]
    risk_event_id: Optional[int] = None
    safety_check_questions: Optional[List[str]] = None
    suggest_trusted_contact_alert: Optional[bool] = False
    trusted_contact_alert_prompt: Optional[str] = None
    prompt_dismissible: Optional[bool] = True


# Legacy ChatMessageOut for backward compatibility
class ChatMessageOut(BaseModel):
    session_id: int
    reply: str
    risk_score: Optional[float] = None


# ---------- Trusted Contacts & Consent ----------

class TrustedContactIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    relationship: str = Field(..., min_length=1, max_length=50)
    phone: str
    priority: int = Field(1, ge=1, le=10)
    consent_type: str = Field("support_network", max_length=50)
    is_primary: bool = False
    allows_support_alerts: bool = False  # Off by default!

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        digits = "".join(filter(str.isdigit, str(v).strip()))
        if len(digits) != 10:
            raise ValueError("phone must be exactly 10 digits")
        return digits


class TrustedContactUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    relationship: Optional[str] = Field(None, min_length=1, max_length=50)
    phone: Optional[str] = None
    priority: Optional[int] = Field(None, ge=1, le=10)
    is_primary: Optional[bool] = None
    is_safe: Optional[bool] = None
    is_available: Optional[bool] = None
    allows_support_alerts: Optional[bool] = None

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        digits = "".join(filter(str.isdigit, str(v).strip()))
        if len(digits) != 10:
            raise ValueError("phone must be exactly 10 digits")
        return digits


class TrustedContactOut(BaseModel):
    id: int
    name: str
    relationship: str
    phone: str
    priority: int
    is_verified: bool
    consent_type: str
    status: str = "pending_invitation"
    is_primary: bool = False
    is_safe: bool = True
    is_available: bool = True
    allows_support_alerts: bool = False
    invitation_token: Optional[str] = None
    invitation_sent_at: Optional[datetime] = None
    invitation_responded_at: Optional[datetime] = None
    opt_out_reason: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SupportRequestCreate(BaseModel):
    contact_id: Optional[int] = None
    message: Optional[str] = "I'm reaching out from Nanba AI for a quick check-in or support."


# ---------- Phase 2: Trusted Support Alerts ----------

class SupportAlertPreviewRequest(BaseModel):
    contact_id: int
    custom_message: Optional[str] = Field(None, max_length=320)
    session_id: Optional[int] = None


class SupportAlertPreviewResponse(BaseModel):
    approval_token: str
    contact_id: int
    recipient_name: str
    recipient_phone_masked: str
    exact_message: str
    character_count: int
    expires_at: datetime
    is_mock: bool
    warning: str


class SupportAlertConfirmRequest(BaseModel):
    approval_token: str
    contact_id: int
    exact_message: str
    idempotency_key: Optional[str] = None
    session_id: Optional[int] = None


class SupportAlertDispatchResponse(BaseModel):
    dispatch_id: int
    approval_id: int
    delivery_status: Literal["pending", "accepted_by_provider", "sent", "delivered", "failed", "unknown"]
    recipient_name: str
    recipient_masked: str
    exact_message: str
    provider_name: str
    provider_message_id: Optional[str] = None
    is_mock: bool
    created_at: datetime
    delivered_at: Optional[datetime] = None
    notice: str


class SupportAlertStatusResponse(BaseModel):
    dispatch_id: int
    delivery_status: Literal["pending", "accepted_by_provider", "sent", "delivered", "failed", "unknown"]
    is_mock: bool
    recipient_masked: str
    provider_name: str
    provider_message_id: Optional[str] = None
    error_message: Optional[str] = None
    updated_at: datetime
    delivered_at: Optional[datetime] = None
    safety_reminder: str


class ContactInvitationResponse(BaseModel):
    action: Literal["accept", "decline", "opt_out"]
    opt_out_reason: Optional[str] = Field(None, max_length=200)


class ContactInvitationPublicView(BaseModel):
    contact_name: str
    student_name: str
    status: str
    allows_support_alerts: bool
    message_explanation: str


class ContactConsentToggleRequest(BaseModel):
    allows_support_alerts: bool
    send_invitation_sms: bool = True


class DismissPromptRequest(BaseModel):
    session_id: Optional[int] = None
    reason: Optional[str] = "dismissed_by_student"


# ---------- Complaints ----------

ComplaintCategory = Literal[
    "harassment", "academic", "facilities", "mental_health", "safety", "other"
]


class ComplaintIn(BaseModel):
    category: ComplaintCategory
    description: str = Field(..., min_length=5, max_length=5000)
    confidentiality_requested: bool = True
    immediate_danger: bool = False
    anonymous: bool = False  # legacy backward compatibility


class ComplaintStatusUpdate(BaseModel):
    status: Literal["open", "assigned", "in_review", "resolved"]
    assigned_to: Optional[int] = None


class ComplaintOut(BaseModel):
    id: int
    user_id: int
    category: str
    description: str
    confidentiality_requested: bool
    immediate_danger: bool
    status: str
    assigned_to: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ---------- Risk Events & Escalations ----------

class RiskEventOut(BaseModel):
    id: int
    user_id: int
    session_id: Optional[int]
    risk_level: str
    trigger_type: str
    confidence_band: str
    action_taken: str
    status: str
    reviewed_by: Optional[int]
    created_at: datetime
    resolved_at: Optional[datetime]
    masked_user_phone: Optional[str] = None

    class Config:
        from_attributes = True


class EscalationOut(BaseModel):
    id: int
    user_id: int
    risk_event_id: int
    destination_type: str
    destination_id: Optional[str]
    status: str
    notification_attempts: int
    acknowledged_at: Optional[datetime]
    created_at: datetime
    updated_at: Optional[datetime]
    risk_level: Optional[str] = None

    class Config:
        from_attributes = True


class StaffQueueSummary(BaseModel):
    pending_escalations: int
    active_risk_events: int
    open_complaints: int
    escalations: List[EscalationOut]
    recent_risk_events: List[RiskEventOut]
    urgent_complaints: List[ComplaintOut]


class RiskAcknowledgeRequest(BaseModel):
    notes: Optional[str] = None


class RiskResolveRequest(BaseModel):
    outcome_summary: str = Field(..., min_length=3)


# ---------- Audit & Consent ----------

class ConsentRecordCreate(BaseModel):
    consent_type: Literal[
        "terms_and_ai_disclosure",
        "trusted_contact_notification",
        "counselor_escalation"
    ]
    version: str = "1.0"
    accepted: bool = True


class ConsentRecordOut(BaseModel):
    id: int
    user_id: int
    consent_type: str
    version: str
    accepted: bool
    accepted_at: datetime
    revoked_at: Optional[datetime]

    class Config:
        from_attributes = True


class MoodCheckIn(BaseModel):
    mood_score: int = Field(..., ge=1, le=10)
    stress_level: Optional[int] = Field(default=3, ge=1, le=10)
    note: Optional[str] = Field(None, max_length=1000)


class MoodCheckInCreate(BaseModel):
    mood_score: int = Field(..., ge=1, le=5, description="Mood score on 1-5 emoji scale")
    note: Optional[str] = Field(None, max_length=1000)
    stress_level: Optional[int] = Field(default=3, ge=1, le=5)


class MoodLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    mood_score: int
    stress_level: Optional[int] = 3
    note: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True


class WeeklyMoodAverage(BaseModel):
    week_number: int
    week_label: str
    start_date: str
    end_date: str
    average_mood: float
    checkins_count: int


class MoodTrendsResponse(BaseModel):
    user_id: int
    period_days: int = 30
    total_checkins: int
    overall_average_mood: Optional[float] = None
    weekly_trends: List[WeeklyMoodAverage] = []
    recent_logs: List[MoodLogOut] = []
