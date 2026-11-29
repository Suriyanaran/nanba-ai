"""
routes/auth_routes.py
---------------------
Authentication routes for phone OTP verification, JWT session tokens,
and privacy disclosures.
"""

import random
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import (
    create_access_token,
    get_current_user,
    otp_store,
    otp_limiter,
    OTP_TTL_MINUTES,
)
from audit_service import log_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/otp")
def send_otp(payload: schemas.OTPRequest, request: Request):
    """
    Generate a 6-digit OTP for the phone number.
    Rate-limited to prevent abuse. Prints to console for dev/MVP.
    """
    client_ip = request.client.host if request.client else "unknown"
    limiter_key = f"{payload.phone}_{client_ip}"
    if not otp_limiter.is_allowed(limiter_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many OTP requests. Please wait a few minutes before trying again."
        )

    otp = f"{random.randint(0, 999999):06d}"
    otp_store[payload.phone] = {
        "otp": otp,
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=OTP_TTL_MINUTES),
    }

    # Mock delivery - in production swap for SMS provider (e.g., MSG91/Twilio)
    print(f"\n[NANBA AUTH] MOCK SMS to {payload.phone}: OTP={otp} (Valid for {OTP_TTL_MINUTES} mins)\n")

    return {
        "message": "OTP generated successfully",
        "phone": payload.phone,
        "otp": otp,  # Included for local development convenience
        "expires_in_minutes": OTP_TTL_MINUTES,
        "dev_note": "For local development/testing, check server console for OTP"
    }


@router.post("/verify", response_model=schemas.TokenResponse)
def verify_otp(payload: schemas.OTPVerify, db: Session = Depends(get_db)):
    """
    Verifies OTP and issues a JWT token. Creates User on first login.
    """
    record = otp_store.get(payload.phone)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No OTP was requested for this phone number"
        )

    if datetime.now(timezone.utc) > record["expires_at"]:
        del otp_store[payload.phone]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP has expired. Please request a new one."
        )

    if payload.otp != record["otp"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect OTP code"
        )

    # Invalidate OTP on successful verification to prevent replay
    del otp_store[payload.phone]

    user = db.query(models.User).filter(models.User.phone == payload.phone).first()
    if user is None:
        user = models.User(phone=payload.phone, role="student")
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_access_token(user.id, role=user.role or "student")

    log_audit_event(
        db=db,
        actor_type="student",
        actor_id=str(user.id),
        action="user_login",
        entity_type="user",
        entity_id=str(user.id),
        metadata_json={"role": user.role},
    )

    return schemas.TokenResponse(
        access_token=token,
        token_type="bearer",
        user_id=user.id,
        role=user.role or "student"
    )


@router.get("/me", response_model=schemas.UserProfile)
def get_profile(current_user: models.User = Depends(get_current_user)):
    """Returns profile for currently authenticated user."""
    return current_user


@router.post("/consent", response_model=schemas.ConsentRecordOut)
def record_consent(
    payload: schemas.ConsentRecordCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Stores explicit user consent record for AI disclosure or notification policies."""
    record = models.ConsentRecord(
        user_id=current_user.id,
        consent_type=payload.consent_type,
        version=payload.version,
        accepted=payload.accepted,
        accepted_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
