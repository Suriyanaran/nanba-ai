"""
audit_service.py
----------------
Audit logging service for Nanba AI.
Ensures accountability and compliance while strictly adhering to privacy:
NEVER logs raw sensitive message bodies into audit records.
"""

from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
import models


def log_audit_event(
    db: Session,
    actor_type: str,
    actor_id: str,
    action: str,
    entity_type: str,
    entity_id: str,
    metadata_json: Optional[Dict[str, Any]] = None,
) -> models.AuditLog:
    """
    Creates an immutable audit log entry.
    Sanitizes any payload to make sure raw chat text is never persisted in audit logs.
    """
    safe_metadata = dict(metadata_json or {})
    # Strip any accidental message text leaks
    for sensitive_key in ["text", "message", "raw_text", "body", "input"]:
        if sensitive_key in safe_metadata:
            safe_metadata[sensitive_key] = "[REDACTED_FOR_PRIVACY]"

    log_entry = models.AuditLog(
        actor_type=actor_type,
        actor_id=str(actor_id),
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        metadata_json=safe_metadata,
    )
    db.add(log_entry)
    db.commit()
    return log_entry
