"""File upload and management routes."""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.files import FileListResponse, UploadedFileResponse
from app.services.file_service import (
    delete_file,
    get_file,
    get_user_files,
    save_uploaded_file,
    validate_file,
)

router = APIRouter(prefix="/files", tags=["files"])

ALLOWED_MIMES = {
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
MAX_SIZE = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@router.post(
    "/upload",
    response_model=UploadedFileResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_file(
    file: UploadFile,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Validate MIME type
    if file.content_type not in ALLOWED_MIMES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file type: {file.content_type}. Only CSV and Excel files are accepted.",
        )

    # Read content and check size
    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    uploaded = await save_uploaded_file(
        db,
        user_id=current_user.id,
        original_name=file.filename or "unnamed",
        content=content,
        mime_type=file.content_type or "application/octet-stream",
    )

    # Trigger validation (non-blocking — updates the record in place)
    await validate_file(db, uploaded)

    return uploaded


@router.get("/", response_model=FileListResponse)
async def list_files(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await get_user_files(
        db, user_id=current_user.id, page=page, per_page=per_page
    )
    return FileListResponse(items=items, total=total, page=page, per_page=per_page)


@router.get("/{file_id}", response_model=UploadedFileResponse)
async def read_file(
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    f = await get_file(db, file_id=file_id, user_id=current_user.id)
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    return f


@router.delete("/{file_id}", response_model=MessageResponse)
async def remove_file(
    file_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    f = await get_file(db, file_id=file_id, user_id=current_user.id)
    if not f:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    await delete_file(db, f)
    return MessageResponse(message="File deleted")


@router.get("/templates/{analysis_type}")
async def download_template(analysis_type: str):
    """Serve a template Excel file for the given analysis type."""
    templates_dir = Path(__file__).resolve().parent.parent.parent / "validators" / "templates"
    # Normalize the name: e.g. "field_trial" -> "field_trial_template.xlsx"
    template_path = templates_dir / f"{analysis_type}_template.xlsx"
    if not template_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No template found for analysis type '{analysis_type}'",
        )
    return FileResponse(
        path=str(template_path),
        filename=template_path.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
