"""Analysis job routes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.analysis import AnalysisJobResponse, JobListResponse, RunAnalysisRequest
from app.schemas.auth import MessageResponse
from app.services.analysis_service import cancel_job, get_job, get_user_jobs, submit_analysis
from app.services.file_service import get_file

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.post(
    "/run/{file_id}",
    response_model=AnalysisJobResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def run_analysis(
    file_id: uuid.UUID,
    body: RunAnalysisRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    f = await get_file(db, file_id=file_id, user_id=current_user.id)
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if f.validation_status != "valid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File validation status is '{f.validation_status}'. Only validated files can be analysed.",
        )

    analysis_type = (body.analysis_type if body and body.analysis_type else None) or f.detected_type
    if not analysis_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot determine analysis type. Please specify analysis_type in the request body.",
        )

    job = await submit_analysis(
        db,
        user_id=current_user.id,
        file_id=file_id,
        analysis_type=analysis_type,
    )
    return job


@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    limit: int | None = Query(None, ge=1, le=100),  # alias for per_page used by frontend
    status_filter: str | None = Query(None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    effective_per_page = limit if limit is not None else per_page
    items, total = await get_user_jobs(
        db,
        user_id=current_user.id,
        page=page,
        per_page=effective_per_page,
        status_filter=status_filter,
    )
    return JobListResponse(items=items, total=total, page=page, per_page=effective_per_page)


@router.get("/jobs/{job_id}", response_model=AnalysisJobResponse)
async def read_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await get_job(db, job_id=job_id, user_id=current_user.id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.delete("/jobs/{job_id}", response_model=MessageResponse)
async def delete_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await get_job(db, job_id=job_id, user_id=current_user.id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    await cancel_job(db, job)
    return MessageResponse(message="Job cancelled / deleted")
