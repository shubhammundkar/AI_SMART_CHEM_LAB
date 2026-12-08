"""
Laboratory Reports API Endpoints for AI Smart Chem Lab.
Provides report generation for experiments, equipment health audits, and safety records
with direct PDF or CSV file downloads.
"""

import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api.auth import get_current_user
from backend.database.connection import get_db
from backend.database.models import Report, User
from backend.services.report_generator import report_generator

router = APIRouter(prefix="/reports", tags=["Reports"])


class GenerateReportRequest(BaseModel):
    report_type: str  # experiment, equipment, safety, ml_evaluation
    target_id: Optional[str] = None  # experiment_id or equipment_id
    format: Optional[str] = "pdf"  # pdf or csv


@router.get("")
def list_reports(
    report_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """Retrieve catalog of generated laboratory reports."""
    query = db.query(Report)
    if report_type:
        query = query.filter(Report.report_type == report_type)

    reports = query.order_by(Report.generated_at.desc()).limit(limit).all()
    return [r.to_dict() for r in reports]


@router.get("/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db)):
    """Retrieve metadata for a specific generated report."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report '{report_id}' not found."
        )
    return report.to_dict()


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_report(
    request: GenerateReportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generate a new laboratory report (PDF or CSV).
    Supports 'experiment', 'equipment', and 'safety' report types.
    """
    rtype = request.report_type.lower()
    fmt = (request.format or "pdf").lower()

    try:
        if rtype == "experiment":
            if not request.target_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="target_id (experiment ID) required for experiment report.")
            res = report_generator.generate_experiment_report(request.target_id, db, format=fmt)
        elif rtype == "equipment":
            if not request.target_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="target_id (equipment ID) required for equipment report.")
            res = report_generator.generate_equipment_report(request.target_id, db, format=fmt)
        elif rtype in ["safety", "compliance"]:
            res = report_generator.generate_safety_report(db, format=fmt)
        else:
            # General laboratory overview safety report
            res = report_generator.generate_safety_report(db, format=fmt)

        return res
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Failed to generate report: {e}")


@router.get("/{report_id}/download")
def download_report(report_id: str, db: Session = Depends(get_db)):
    """Download generated PDF or CSV document."""
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report or not report.file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report document not found.")

    file_path = Path(report.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Physical report file not found on server disk.")

    media_type = "application/pdf" if file_path.suffix.lower() == ".pdf" else "text/csv"
    filename = file_path.name

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type=media_type
    )
