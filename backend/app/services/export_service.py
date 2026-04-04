"""Export generation service with caching."""
import json
import logging
import os
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.result import Result
from app.models.analysis_job import AnalysisJob
from app.models.uploaded_file import UploadedFile

logger = logging.getLogger(__name__)


async def _get_result(job_id, db: AsyncSession):
    uuid = UUID(job_id) if isinstance(job_id, str) else job_id
    res = await db.execute(select(Result).where(Result.job_id == uuid))
    return res.scalar_one_or_none()


async def _load_raw_df(job_id, db: AsyncSession):
    import pandas as pd
    uuid = UUID(job_id) if isinstance(job_id, str) else job_id
    job_res = await db.execute(select(AnalysisJob).where(AnalysisJob.id == uuid))
    job = job_res.scalar_one_or_none()
    if not job:
        return None
    file_res = await db.execute(select(UploadedFile).where(UploadedFile.id == job.file_id))
    uploaded = file_res.scalar_one_or_none()
    if not uploaded:
        return None
    if uploaded.storage_path.endswith(".csv"):
        return pd.read_csv(uploaded.storage_path)
    return pd.read_excel(uploaded.storage_path)


def _ensure_export_dir():
    os.makedirs(settings.EXPORT_DIR, exist_ok=True)


async def get_or_generate_word(job_id: str, db: AsyncSession) -> bytes:
    from app.exporters.word_exporter import generate_word_report
    result = await _get_result(job_id, db)
    if not result:
        raise FileNotFoundError("Result not found")
    if result.export_word_path and os.path.exists(result.export_word_path):
        with open(result.export_word_path, "rb") as f:
            return f.read()
    _ensure_export_dir()
    word_bytes = generate_word_report(
        result_data=result.stats_json,
        charts=result.charts_json,
        interpretation=result.interpretation_text,
        recommendations=result.recommendations or ""
    )
    path = os.path.join(settings.EXPORT_DIR, f"{job_id}_report.docx")
    with open(path, "wb") as f:
        f.write(word_bytes)
    result.export_word_path = path
    await db.commit()
    return word_bytes


async def get_or_generate_pdf(job_id: str, db: AsyncSession) -> bytes:
    from app.exporters.pdf_exporter import generate_pdf_report
    result = await _get_result(job_id, db)
    if not result:
        raise FileNotFoundError("Result not found")
    if result.export_pdf_path and os.path.exists(result.export_pdf_path):
        with open(result.export_pdf_path, "rb") as f:
            return f.read()
    _ensure_export_dir()
    pdf_bytes = generate_pdf_report(
        result_data=result.stats_json,
        charts=result.charts_json,
        interpretation=result.interpretation_text,
        recommendations=result.recommendations or ""
    )
    path = os.path.join(settings.EXPORT_DIR, f"{job_id}_report.pdf")
    with open(path, "wb") as f:
        f.write(pdf_bytes)
    result.export_pdf_path = path
    await db.commit()
    return pdf_bytes


async def get_or_generate_excel(job_id: str, db: AsyncSession) -> bytes:
    from app.exporters.excel_exporter import generate_excel_report
    result = await _get_result(job_id, db)
    if not result:
        raise FileNotFoundError("Result not found")
    if result.export_excel_path and os.path.exists(result.export_excel_path):
        with open(result.export_excel_path, "rb") as f:
            return f.read()
    raw_df = await _load_raw_df(job_id, db)
    _ensure_export_dir()
    excel_bytes = generate_excel_report(
        result_data=result.stats_json,
        charts=result.charts_json,
        raw_df=raw_df
    )
    path = os.path.join(settings.EXPORT_DIR, f"{job_id}_report.xlsx")
    with open(path, "wb") as f:
        f.write(excel_bytes)
    result.export_excel_path = path
    await db.commit()
    return excel_bytes


async def get_or_generate_zip(job_id: str, db: AsyncSession) -> bytes:
    from app.exporters.zip_bundler import generate_zip
    result = await _get_result(job_id, db)
    if not result:
        raise FileNotFoundError("Result not found")
    if result.export_zip_path and os.path.exists(result.export_zip_path):
        with open(result.export_zip_path, "rb") as f:
            return f.read()
    word_bytes = await get_or_generate_word(job_id, db)
    pdf_bytes = await get_or_generate_pdf(job_id, db)
    excel_bytes = await get_or_generate_excel(job_id, db)
    zip_bytes = generate_zip(word_bytes, pdf_bytes, excel_bytes, job_id)
    _ensure_export_dir()
    path = os.path.join(settings.EXPORT_DIR, f"{job_id}_report.zip")
    with open(path, "wb") as f:
        f.write(zip_bytes)
    result.export_zip_path = path
    await db.commit()
    return zip_bytes
