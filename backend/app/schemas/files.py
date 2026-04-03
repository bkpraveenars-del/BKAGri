"""Pydantic schemas for file endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class UploadedFileResponse(BaseModel):
    id: uuid.UUID
    original_name: str
    file_size_bytes: int
    mime_type: str
    detected_type: str | None
    validation_status: str
    validation_errors: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}


class FileListResponse(BaseModel):
    items: list[UploadedFileResponse]
    total: int
    page: int
    per_page: int
