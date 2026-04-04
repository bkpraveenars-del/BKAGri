"""Pydantic schemas for analysis endpoints."""

import uuid
from datetime import datetime

from pydantic import BaseModel


class RunAnalysisRequest(BaseModel):
    analysis_type: str | None = None  # if None, auto-detect from file


class AnalysisJobResponse(BaseModel):
    id: uuid.UUID
    file_id: uuid.UUID
    analysis_type: str
    status: str
    progress_pct: float
    error_message: str | None
    celery_task_id: str | None
    original_name: str | None = None  # from linked UploadedFile
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    items: list[AnalysisJobResponse]
    total: int
    page: int
    per_page: int


class ResultResponse(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    stats_json: dict
    charts_json: dict
    interpretation_text: str
    recommendations: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ChartsResponse(BaseModel):
    job_id: uuid.UUID
    charts_json: dict


class InterpretationResponse(BaseModel):
    job_id: uuid.UUID
    interpretation_text: str
    recommendations: str | None
