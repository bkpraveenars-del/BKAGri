"""Export routes: generate and serve Word, PDF, Excel, ZIP for a given job."""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.database import get_db
from app.models.analysis_job import AnalysisJob
from app.models.result import Result
from app.models.user import User
from app.services.export_service import (
    generate_excel,
    generate_pdf,
    generate_word,
    generate_zip,
)

router = APIRouter(prefix="/export", tags=["export"])


async def _get_result(
    db: AsyncSession, job_id: uuid.UUID, user_id: uuid.UUID
) -> Result:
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
            detail="Result not found",
        )
    return result


def _file_response(path: str, media_type: str, filename: str) -> FileResponse:
    p = Path(path)
    if not p.is_file():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Generated export file not found on disk",
        )
    return FileResponse(path=str(p), media_type=media_type, filename=filename)


@router.get("/{job_id}/word")
async def export_word(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await _get_result(db, job_id, current_user.id)
    if not result.export_word_path:
        path = await generate_word(db, result)
    else:
        path = result.export_word_path
        if not Path(path).is_file():
            path = await generate_word(db, result)
    return _file_response(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=f"phenovista_report_{job_id}.docx",
    )


@router.get("/{job_id}/pdf")
async def export_pdf(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await _get_result(db, job_id, current_user.id)
    if not result.export_pdf_path:
        path = await generate_pdf(db, result)
    else:
        path = result.export_pdf_path
        if not Path(path).is_file():
            path = await generate_pdf(db, result)
    return _file_response(
        path,
        media_type="application/pdf",
        filename=f"phenovista_report_{job_id}.pdf",
    )


@router.get("/{job_id}/excel")
async def export_excel(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await _get_result(db, job_id, current_user.id)
    if not result.export_excel_path:
        path = await generate_excel(db, result)
    else:
        path = result.export_excel_path
        if not Path(path).is_file():
            path = await generate_excel(db, result)
    return _file_response(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=f"phenovista_results_{job_id}.xlsx",
    )


@router.get("/{job_id}/zip")
async def export_zip(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await _get_result(db, job_id, current_user.id)
    if not result.export_zip_path:
        path = await generate_zip(db, result)
    else:
        path = result.export_zip_path
        if not Path(path).is_file():
            path = await generate_zip(db, result)
    return _file_response(
        path,
        media_type="application/zip",
        filename=f"phenovista_bundle_{job_id}.zip",
    )
