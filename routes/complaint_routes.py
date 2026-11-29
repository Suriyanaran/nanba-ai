"""
routes/complaint_routes.py
--------------------------
Grievance and student complaint endpoints with strict authorization.
Students can only access their own submissions.
Counselors/staff can triage and update status.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
import models
import schemas
from auth import get_current_user, require_role
from complaint_service import create_complaint, update_complaint_status

router = APIRouter(tags=["Complaints"])


@router.post("/complaints", response_model=schemas.ComplaintOut, status_code=status.HTTP_201_CREATED)
def file_complaint(
    payload: schemas.ComplaintIn,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Submits a confidential grievance or complaint."""
    return create_complaint(
        db=db,
        user_id=current_user.id,
        category=payload.category,
        description=payload.description,
        confidentiality_requested=payload.confidentiality_requested,
        immediate_danger=payload.immediate_danger,
        anonymous=payload.anonymous,
    )


@router.get("/complaints/my", response_model=List[schemas.ComplaintOut])
@router.get("/complaints", response_model=List[schemas.ComplaintOut])
def list_my_complaints(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Lists complaints filed by the current student."""
    return (
        db.query(models.Complaint)
        .filter(models.Complaint.user_id == current_user.id)
        .order_by(models.Complaint.created_at.desc())
        .all()
    )


@router.get("/complaints/{case_id}", response_model=schemas.ComplaintOut)
def get_complaint_details(
    case_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Retrieves complaint details.
    A student can only view their own complaint.
    Counselors and Admins can view any complaint or assigned complaint.
    """
    complaint = db.query(models.Complaint).filter(models.Complaint.id == case_id).first()
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")

    # Authorization check
    is_staff = getattr(current_user, "role", "student") in ["counselor", "admin"]
    if complaint.user_id != current_user.id and not is_staff:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: You cannot view complaints filed by other students"
        )

    return complaint


@router.patch("/complaints/{case_id}/status", response_model=schemas.ComplaintOut)
def update_status(
    case_id: int,
    payload: schemas.ComplaintStatusUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_role(["counselor", "admin"])),
):
    """Allows staff/counselor to update status and triage complaints."""
    complaint = update_complaint_status(
        db=db,
        complaint_id=case_id,
        status=payload.status,
        actor_id=current_user.id,
        assigned_to=payload.assigned_to,
    )
    if not complaint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Complaint not found")
    return complaint
