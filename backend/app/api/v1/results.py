"""Result retrieval routes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.analysis_job import AnalysisJob
from app.models.result import Result
from app.models.user import User
from app.schemas.analysis import ChartsResponse, InterpretationResponse, ResultResponse

router = APIRouter(prefix="/results", tags=["results"])


async def _get_result(
    db: AsyncSession, job_id: uuid.UUID, user_id: uuid.UUID
) -> Result:
    """Fetch result for a job owned by the given user, or raise 404."""
    stmt = (
        select(Result)
        .join(AnalysisJob, AnalysisJob.id == Result.job_id)
        .where(Result.job_id == job_id, AnalysisJob.user_id == user_id)
    )
    row = await db.execute(stmt)
    result = row.scalar_one_or_none()
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Result not found (job may still be running or does not exist)",
        )
    return result


@router.get("/{job_id}", response_model=ResultResponse)
async def read_result(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _get_result(db, job_id, current_user.id)


@router.get("/{job_id}/charts", response_model=ChartsResponse)
async def read_charts(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await _get_result(db, job_id, current_user.id)
    return ChartsResponse(job_id=job_id, charts_json=result.charts_json)


@router.get("/{job_id}/interpretation", response_model=InterpretationResponse)
async def read_interpretation(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await _get_result(db, job_id, current_user.id)
    return InterpretationResponse(
        job_id=job_id,
        interpretation_text=result.interpretation_text,
        recommendations=result.recommendations,
    )
