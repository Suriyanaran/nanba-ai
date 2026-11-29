"""
models.py
---------
SQLAlchemy ORM models for Nanba AI student wellbeing system.

All models use UTC timestamps and strict relational integrity.
Provides backward compatibility with previous MVP tables while adding
first-class safety, audit, consent, risk, and staff escalation models.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    text,
)
from sqlalchemy.orm import relationship
from database import Base, engine


def utcnow():
    """Timezone-aware UTC timestamp used as a default across models."""
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    phone = Column(String(15), unique=True, index=True, nullable=False)
    name = Column(String(100), nullable=True)
    college_id = Column(String(50), nullable=True)
    role = Column(String(20), default="student", nullable=False)  # student, counselor, admin
    created_at = Column(DateTime, default=utcnow, nullable=False)

    mood_logs = relationship(
        "MoodLog", back_populates="user", cascade="all, delete-orphan"
    )
    trusted_contacts = relationship(
        "TrustedContact", back_populates="user", cascade="all, delete-orphan"
    )
    chat_sessions = relationship(
        "ChatSession", back_populates="user", cascade="all, delete-orphan"
    )
    complaints = relationship(
        "Complaint", foreign_keys="[Complaint.user_id]", back_populates="user", cascade="all, delete-orphan"
    )
    risk_events = relationship(
        "RiskEvent", foreign_keys="[RiskEvent.user_id]", back_populates="user", cascade="all, delete-orphan"
    )
    escalations = relationship(
        "Escalation", back_populates="user", cascade="all, delete-orphan"
    )
    consent_records = relationship(
        "ConsentRecord", back_populates="user", cascade="all, delete-orphan"
    )
    support_alert_approvals = relationship(
        "SupportAlertApproval", back_populates="user", cascade="all, delete-orphan"
    )
    support_alert_dispatches = relationship(
        "SupportAlertDispatch", back_populates="user", cascade="all, delete-orphan"
    )


class MoodLog(Base):
    __tablename__ = "mood_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    mood_score = Column(Integer, nullable=False)  # 1-10 scale
    stress_level = Column(Integer, nullable=False)  # 1-10 scale
    note = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="mood_logs")


class TrustedContact(Base):
    __tablename__ = "trusted_contacts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    relationship_type = Column(String(50), nullable=True, default="friend")  # relationship/relation
    relation = Column(String(50), nullable=True, default="friend")  # legacy compatibility
    phone = Column(String(15), nullable=False)
    priority = Column(Integer, default=1, nullable=False)  # 1 = highest priority
    is_verified = Column(Boolean, default=False, nullable=False)
    consent_type = Column(String(50), default="support_network", nullable=False)
    
    # Phase 2 Consent and Contact Safety fields:
    # Alert sharing is off by default. Contacts require invitation acceptance to receive support alerts.
    status = Column(String(30), default="pending_invitation", nullable=False)  # pending_invitation, accepted, declined, opted_out
    is_primary = Column(Boolean, default=False, nullable=False)
    is_safe = Column(Boolean, default=True, nullable=False)  # Student can mark contact unsafe
    is_available = Column(Boolean, default=True, nullable=False)  # Student or contact can mark unavailable
    allows_support_alerts = Column(Boolean, default=False, nullable=False)  # Alert sharing OFF by default
    invitation_token = Column(String(64), unique=True, index=True, nullable=True)
    invitation_sent_at = Column(DateTime, nullable=True)
    invitation_responded_at = Column(DateTime, nullable=True)
    opt_out_reason = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="trusted_contacts")
    support_approvals = relationship("SupportAlertApproval", back_populates="contact", cascade="all, delete-orphan")
    support_dispatches = relationship("SupportAlertDispatch", back_populates="contact", cascade="all, delete-orphan")

    @property
    def relationship(self):
        return self.relationship_type or self.relation or "friend"


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    messages = Column(JSON, nullable=False, default=list)  # list of {role, text, ts, ...}
    risk_score = Column(Float, nullable=True)  # 0.0-1.0
    status = Column(String(20), default="active", nullable=False)  # active, crisis_mode, closed
    timestamp = Column(DateTime, default=utcnow, nullable=False)

    user = relationship("User", back_populates="chat_sessions")
    risk_events = relationship("RiskEvent", back_populates="chat_session", cascade="all, delete-orphan")


class RiskEvent(Base):
    """
    Time-bound safety risk incident record.
    Never stores permanent labels such as 'suicidal user'.
    Stores event specifics, reason codes, action taken, and review status.
    """
    __tablename__ = "risk_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=True, index=True)
    message_id = Column(String(100), nullable=True)
    risk_level = Column(String(20), nullable=False)  # normal, distressed, high, critical
    trigger_type = Column(String(50), nullable=False)  # none, hopelessness, self_harm, suicidal_intent, suicidal_plan, attempt, abuse, psychosis, unknown
    confidence_band = Column(String(20), nullable=False)  # low, medium, high
    action_taken = Column(String(100), nullable=False)  # standard_reply, grounding_prompt, safety_questions, full_crisis_lockout
    status = Column(String(20), default="active", nullable=False)  # active, under_review, resolved, acknowledged
    reviewed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    user = relationship("User", foreign_keys=[user_id], back_populates="risk_events")
    reviewer = relationship("User", foreign_keys=[reviewed_by])
    chat_session = relationship("ChatSession", back_populates="risk_events")
    escalations = relationship("Escalation", back_populates="risk_event", cascade="all, delete-orphan")


class Escalation(Base):
    """
    Escalation routing record for high/critical incidents to designated pilot contacts/counselors.
    """
    __tablename__ = "escalations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    risk_event_id = Column(Integer, ForeignKey("risk_events.id"), nullable=False, index=True)
    destination_type = Column(String(50), nullable=False)  # counselor, pilot_lead, trusted_contact, duty_staff
    destination_id = Column(String(100), nullable=True)  # phone, counselor ID, or desk name
    status = Column(String(20), default="pending", nullable=False)  # pending, acknowledged, dispatched, resolved
    notification_attempts = Column(Integer, default=1, nullable=False)
    acknowledged_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="escalations")
    risk_event = relationship("RiskEvent", back_populates="escalations")


class Complaint(Base):
    """
    Structured grievance / complaint submission with privacy flags and triage status.
    """
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    category = Column(String(50), nullable=False)  # harassment, academic, facilities, mental_health, safety, other
    description = Column(Text, nullable=False)
    confidentiality_requested = Column(Boolean, default=True, nullable=False)
    immediate_danger = Column(Boolean, default=False, nullable=False)
    anonymous = Column(Boolean, default=False, nullable=False)  # legacy compatibility
    status = Column(String(20), default="open", nullable=False)  # open, assigned, in_review, resolved
    assigned_to = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    user = relationship("User", foreign_keys=[user_id], back_populates="complaints")
    assignee = relationship("User", foreign_keys=[assigned_to])


class AuditLog(Base):
    """
    Immutable audit logging for security, compliance, safety overrides, and role actions.
    No raw private message bodies are stored in audit logs.
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_type = Column(String(20), nullable=False)  # student, counselor, admin, system
    actor_id = Column(String(50), nullable=False)
    action = Column(String(50), nullable=False)  # login, chat_risk_detected, crisis_triggered, escalation_created, staff_review, contact_added
    entity_type = Column(String(50), nullable=False)  # user, risk_event, escalation, complaint, trusted_contact
    entity_id = Column(String(50), nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class ConsentRecord(Base):
    """
    Privacy, telemetry, and emergency notification explicit consent records.
    """
    __tablename__ = "consent_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    consent_type = Column(String(50), nullable=False)  # terms_and_ai_disclosure, trusted_contact_notification, counselor_escalation
    version = Column(String(20), default="1.0", nullable=False)
    accepted = Column(Boolean, default=True, nullable=False)
    accepted_at = Column(DateTime, default=utcnow, nullable=False)
    revoked_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="consent_records")


class SupportAlertApproval(Base):
    """
    Cryptographically and relationally bound approval record for outgoing student support alert.
    Binds: user_id, contact_id, resolved destination phone, exact message hash, and TTL.
    Prevents altered message text, changed recipients, or expired dispatch.
    """
    __tablename__ = "support_alert_approvals"

    id = Column(Integer, primary_key=True, index=True)
    approval_token = Column(String(64), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    contact_id = Column(Integer, ForeignKey("trusted_contacts.id"), nullable=False, index=True)
    recipient_name = Column(String(100), nullable=False)
    recipient_phone = Column(String(15), nullable=False)  # Server-side destination
    masked_phone = Column(String(15), nullable=False)      # Masked for UI preview (e.g. ******3210)
    exact_message = Column(Text, nullable=False)
    message_hash = Column(String(64), nullable=False)     # SHA256 of exact_message
    idempotency_key = Column(String(64), unique=True, index=True, nullable=True)
    status = Column(String(20), default="pending", nullable=False)  # pending, confirmed, dispatched, rejected, expired, cancelled
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    confirmed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="support_alert_approvals")
    contact = relationship("TrustedContact", back_populates="support_approvals")
    dispatches = relationship("SupportAlertDispatch", back_populates="approval", cascade="all, delete-orphan")


class SupportAlertDispatch(Base):
    """
    Durable delivery tracking record for approved support alerts.
    Tracks provider acceptance, actual delivery status, retries, and errors.
    Does NOT store raw student chat, diagnoses, or full phone numbers in audit logs.
    """
    __tablename__ = "support_alert_dispatches"

    id = Column(Integer, primary_key=True, index=True)
    approval_id = Column(Integer, ForeignKey("support_alert_approvals.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    contact_id = Column(Integer, ForeignKey("trusted_contacts.id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=True, index=True)
    recipient_masked = Column(String(15), nullable=False)
    exact_message = Column(Text, nullable=False)
    provider_name = Column(String(30), default="mock", nullable=False)  # mock, twilio
    provider_message_id = Column(String(100), nullable=True, index=True)
    delivery_status = Column(String(30), default="pending", nullable=False)  # pending, accepted_by_provider, sent, delivered, failed, unknown
    is_mock = Column(Boolean, default=True, nullable=False)
    error_code = Column(String(50), nullable=True)
    error_message = Column(String(255), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    max_retries = Column(Integer, default=3, nullable=False)
    contact_ack_token = Column(String(64), unique=True, index=True, nullable=True)
    contact_acknowledged_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)
    delivered_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="support_alert_dispatches")
    contact = relationship("TrustedContact", back_populates="support_dispatches")
    approval = relationship("SupportAlertApproval", back_populates="dispatches")


def safe_upgrade_sqlite():
    """
    Safely inspects existing tables in SQLite and adds missing columns
    without dropping or modifying existing data in nanba.db.
    """
    with engine.connect() as conn:
        # Check users table
        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(users)"))]
        if "role" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'student'"))

        # Check trusted_contacts
        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(trusted_contacts)"))]
        if columns:
            if "relationship_type" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN relationship_type VARCHAR(50) DEFAULT 'friend'"))
            if "is_verified" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN is_verified BOOLEAN DEFAULT 0"))
            if "consent_type" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN consent_type VARCHAR(50) DEFAULT 'support_network'"))
            if "created_at" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN created_at DATETIME"))
            if "updated_at" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN updated_at DATETIME"))
            if "status" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN status VARCHAR(30) DEFAULT 'pending_invitation'"))
            if "is_primary" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN is_primary BOOLEAN DEFAULT 0"))
            if "is_safe" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN is_safe BOOLEAN DEFAULT 1"))
            if "is_available" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN is_available BOOLEAN DEFAULT 1"))
            if "allows_support_alerts" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN allows_support_alerts BOOLEAN DEFAULT 0"))
            if "invitation_token" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN invitation_token VARCHAR(64)"))
            if "invitation_sent_at" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN invitation_sent_at DATETIME"))
            if "invitation_responded_at" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN invitation_responded_at DATETIME"))
            if "opt_out_reason" not in columns:
                conn.execute(text("ALTER TABLE trusted_contacts ADD COLUMN opt_out_reason VARCHAR(255)"))

        # Check complaints
        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(complaints)"))]
        if columns:
            if "confidentiality_requested" not in columns:
                conn.execute(text("ALTER TABLE complaints ADD COLUMN confidentiality_requested BOOLEAN DEFAULT 1"))
            if "immediate_danger" not in columns:
                conn.execute(text("ALTER TABLE complaints ADD COLUMN immediate_danger BOOLEAN DEFAULT 0"))
            if "assigned_to" not in columns:
                conn.execute(text("ALTER TABLE complaints ADD COLUMN assigned_to INTEGER"))
            if "updated_at" not in columns:
                conn.execute(text("ALTER TABLE complaints ADD COLUMN updated_at DATETIME"))
            if "resolved_at" not in columns:
                conn.execute(text("ALTER TABLE complaints ADD COLUMN resolved_at DATETIME"))

        # Check chat_sessions
        columns = [row[1] for row in conn.execute(text("PRAGMA table_info(chat_sessions)"))]
        if columns:
            if "status" not in columns:
                conn.execute(text("ALTER TABLE chat_sessions ADD COLUMN status VARCHAR(20) DEFAULT 'active'"))

        conn.commit()

    # Ensure any new tables are created
    Base.metadata.create_all(bind=engine)
