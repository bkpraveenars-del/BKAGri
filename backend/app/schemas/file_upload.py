from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class FileUploadResponse(BaseModel):
    id: UUID
    original_name: str
    stored_name: str
    file_size_bytes: int
    mime_type: str
    detected_type: Optional[str] = None
    validation_status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class FileValidationResponse(BaseModel):
    id: UUID
    original_name: str
    validation_status: str
    detected_type: Optional[str] = None
    validation_errors: Optional[dict] = None

    model_config = {"from_attributes": True}


class FileListResponse(BaseModel):
    files: list[FileUploadResponse]
    total: int

    model_config = {"from_attributes": True}
