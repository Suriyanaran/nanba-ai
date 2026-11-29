"""
routes/mood_routes.py
---------------------
Student mood check-in and 30-day trend analysis endpoints.

Endpoints:
- POST /api/mood: Log mood check-in (score 1-5 + note)
- GET /api/mood/trends/{user_id}: 30-day weekly average mood trends
- GET /api/mood/my: Current student's recent mood logs
"""

from datetime import datetime, timezone, timedelta
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import get_current_user
from audit_service import log_audit_event

router = APIRouter(tags=["Mood Check-in & Trends"])


@router.post("/api/mood", response_model=schemas.MoodLogOut, status_code=status.HTTP_201_CREATED)
@router.post("/mood", response_model=schemas.MoodLogOut, status_code=status.HTTP_201_CREATED)
def submit_mood_checkin(
    payload: schemas.MoodCheckInCreate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Submits a daily or ad-hoc student mood check-in.
    Score: 1 (Very Low / Struggling) to 5 (Great / Energized).
    """
    mood_entry = models.MoodLog(
        user_id=current_user.id,
        mood_score=payload.mood_score,
        stress_level=payload.stress_level or 3,
        note=payload.note,
        timestamp=datetime.now(timezone.utc),
    )
    db.add(mood_entry)
    db.commit()
    db.refresh(mood_entry)

    log_audit_event(
        db,
        actor_type="student",
        actor_id=current_user.id,
        action="mood_checkin_submitted",
        entity_type="mood_log",
        entity_id=mood_entry.id,
        metadata_json={
            "mood_score": payload.mood_score,
            "has_note": bool(payload.note),
        },
    )

    return mood_entry


@router.get("/api/mood/trends/{user_id}", response_model=schemas.MoodTrendsResponse)
@router.get("/mood/trends/{user_id}", response_model=schemas.MoodTrendsResponse)
def get_mood_trends(
    user_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retrieves 30-day weekly aggregated mood averages and trend patterns.
    Enforces privacy: only the student or campus staff may access.
    """
    # Privacy authorization check
    if current_user.role not in ["counselor", "admin"] and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: You may only view your own mood trends."
        )

    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)

    logs = (
        db.query(models.MoodLog)
        .filter(models.MoodLog.user_id == user_id, models.MoodLog.timestamp >= thirty_days_ago)
        .order_by(models.MoodLog.timestamp.asc())
        .all()
    )

    total_checkins = len(logs)
    overall_avg = (
        round(sum(log.mood_score for log in logs) / total_checkins, 2)
        if total_checkins > 0
        else None
    )

    # Divide 30 days into 4 chronological weekly buckets
    # Week 1: Day -28 to -21
    # Week 2: Day -21 to -14
    # Week 3: Day -14 to -7
    # Week 4: Day -7 to 0 (most recent)
    weekly_trends = []
    for week_idx in range(4):
        w_start = thirty_days_ago + timedelta(days=week_idx * 7)
        w_end = (thirty_days_ago + timedelta(days=(week_idx + 1) * 7)) if week_idx < 3 else now

        week_logs = [l for l in logs if w_start <= (l.timestamp if l.timestamp.tzinfo else l.timestamp.replace(tzinfo=timezone.utc)) <= w_end]
        w_count = len(week_logs)
        w_avg = round(sum(l.mood_score for l in week_logs) / w_count, 2) if w_count > 0 else 0.0

        weekly_trends.append(
            schemas.WeeklyMoodAverage(
                week_number=week_idx + 1,
                week_label=f"Week {week_idx + 1}",
                start_date=w_start.strftime("%b %d"),
                end_date=w_end.strftime("%b %d"),
                average_mood=w_avg,
                checkins_count=w_count,
            )
        )

    return schemas.MoodTrendsResponse(
        user_id=user_id,
        period_days=30,
        total_checkins=total_checkins,
        overall_average_mood=overall_avg,
        weekly_trends=weekly_trends,
        recent_logs=logs[-10:],
    )


@router.get("/api/mood/my", response_model=List[schemas.MoodLogOut])
@router.get("/mood/my", response_model=List[schemas.MoodLogOut])
def get_my_mood_logs(
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns the authenticated student's 15 most recent mood check-ins."""
    return (
        db.query(models.MoodLog)
        .filter(models.MoodLog.user_id == current_user.id)
        .order_by(models.MoodLog.timestamp.desc())
        .limit(15)
        .all()
    )
