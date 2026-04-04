"""Analysis orchestration service."""
import json
import logging
import os
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.analysis_job import AnalysisJob
from app.models.uploaded_file import UploadedFile
from app.models.result import Result
from app.analysis.base import AbstractAnalyzer
from app.validators.schema_validator import validate_file
from app.exporters.chart_renderer import render_all_charts
from app.agent.claude_agent import PhenovistaAgent

logger = logging.getLogger(__name__)

# Map analysis type strings to analyzer classes (imported lazily)
def _get_analyzer(analysis_type: str) -> AbstractAnalyzer:
    from app.analysis.field_trial.anova import ANOVAAnalyzer
    from app.analysis.field_trial.rcbd import RCBDAnalyzer
    from app.analysis.field_trial.mixed_models import MixedModelAnalyzer
    from app.analysis.classical.ttest import TTestAnalyzer
    from app.analysis.classical.chi_square import ChiSquareAnalyzer
    from app.analysis.classical.posthoc import PostHocAnalyzer
    from app.analysis.classical.correlation_regression import CorrelationRegressionAnalyzer
    from app.analysis.classical.path_analysis import PathAnalyzer
    from app.analysis.classical.d2_analysis import D2Analyzer
    from app.analysis.classical.dfa import DFAAnalyzer
    from app.analysis.mating_designs.line_tester import LineTesterAnalyzer
    from app.analysis.mating_designs.diallel import DiallelAnalyzer
    from app.analysis.mating_designs.partial_diallel import PartialDiallelAnalyzer
    from app.analysis.mating_designs.nc1 import NCI_Analyzer
    from app.analysis.mating_designs.nc2 import NCII_Analyzer
    from app.analysis.mating_designs.nc3 import NCIII_Analyzer
    from app.analysis.mating_designs.ttc import TTC_Analyzer
    from app.analysis.mating_designs.gma import GenerationMeanAnalyzer
    from app.analysis.gxe.ammi import AMMIAnalyzer
    from app.analysis.gxe.gge import GGEAnalyzer
    from app.analysis.gxe.stability import StabilityAnalyzer
    from app.analysis.genomic.gwas import GWASAnalyzer
    from app.analysis.genomic.genomic_prediction import GenomicPredictionAnalyzer
    from app.analysis.pedigree.lineage import LineageAnalyzer
    from app.analysis.pedigree.crossing import CrossingAnalyzer

    ANALYZER_MAP = {
        "field_trial": ANOVAAnalyzer,
        "rcbd": RCBDAnalyzer,
        "blup": MixedModelAnalyzer,
        "ttest": TTestAnalyzer,
        "chi_square": ChiSquareAnalyzer,
        "posthoc": PostHocAnalyzer,
        "correlation_regression": CorrelationRegressionAnalyzer,
        "path_analysis": PathAnalyzer,
        "d2_analysis": D2Analyzer,
        "dfa": DFAAnalyzer,
        "line_tester": LineTesterAnalyzer,
        "diallel": DiallelAnalyzer,
        "partial_diallel": PartialDiallelAnalyzer,
        "nc1": NCI_Analyzer,
        "nc2": NCII_Analyzer,
        "nc3": NCIII_Analyzer,
        "ttc": TTC_Analyzer,
        "gma": GenerationMeanAnalyzer,
        "ammi": AMMIAnalyzer,
        "gge": GGEAnalyzer,
        "stability": StabilityAnalyzer,
        "gwas": GWASAnalyzer,
        "genomic_prediction": GenomicPredictionAnalyzer,
        "pedigree": LineageAnalyzer,
        "pedigree_crossing": CrossingAnalyzer,
    }
    cls = ANALYZER_MAP.get(analysis_type)
    if cls is None:
        cls = ANOVAAnalyzer  # fallback
    return cls()


async def execute_analysis(job_id: str, db: AsyncSession) -> None:
    """Main orchestration function called from Celery task."""
    job_uuid = UUID(job_id) if isinstance(job_id, str) else job_id

    # Fetch job
    result_job = await db.execute(select(AnalysisJob).where(AnalysisJob.id == job_uuid))
    job = result_job.scalar_one_or_none()
    if not job:
        logger.error(f"Job {job_id} not found")
        return

    try:
        # Mark running
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        job.progress_pct = 10
        await db.commit()

        # Fetch file record
        file_result = await db.execute(select(UploadedFile).where(UploadedFile.id == job.file_id))
        uploaded_file = file_result.scalar_one_or_none()
        if not uploaded_file:
            raise RuntimeError("Uploaded file not found")

        # Load DataFrame
        storage_path = uploaded_file.storage_path
        if storage_path.endswith(".csv"):
            df = pd.read_csv(storage_path)
        else:
            df = pd.read_excel(storage_path)

        job.progress_pct = 25
        await db.commit()

        # Detect analysis type
        analysis_type = job.analysis_type
        if not analysis_type or analysis_type == "unknown":
            validation = validate_file(df)
            analysis_type = validation.get("detected_type", "field_trial")
            if validation.get("confidence", 0) < 0.6:
                agent = PhenovistaAgent()
                headers = df.columns.tolist()
                sample = df.head(5).values.tolist()
                detect_result = agent.detect_type(headers, sample, len(df), len(df.columns))
                analysis_type = detect_result.get("analysis_type", "field_trial")

        job.analysis_type = analysis_type
        job.progress_pct = 40
        await db.commit()

        # Run analysis
        analyzer = _get_analyzer(analysis_type)
        analysis_result = analyzer.run(df)

        job.progress_pct = 60
        await db.commit()

        # Render charts
        charts_dict = render_all_charts(analysis_result.chart_specs)

        job.progress_pct = 75
        await db.commit()

        # Get Claude interpretation
        agent = PhenovistaAgent()
        interpretation = agent.interpret(
            analysis_type=analysis_type,
            stats_summary=analysis_result.summary_stats,
            metadata=analysis_result.metadata
        )

        job.progress_pct = 90
        await db.commit()

        # Store Result
        result_record = Result(
            job_id=job.id,
            stats_json={"tables": [
                {"title": t["title"], "columns": t["columns"], "rows": t["rows"]}
                for t in analysis_result.tables
            ], "summary": analysis_result.summary_stats},
            charts_json=charts_dict,
            interpretation_text=interpretation,
            recommendations=_extract_recommendations(interpretation),
        )
        db.add(result_record)
        job.status = "completed"
        job.progress_pct = 100
        job.completed_at = datetime.now(timezone.utc)
        await db.commit()
        logger.info(f"Job {job_id} completed successfully")

    except Exception as exc:
        logger.error(f"Job {job_id} failed: {exc}", exc_info=True)
        job.status = "failed"
        job.error_message = str(exc)
        await db.commit()
        raise


async def submit_analysis(
    db: AsyncSession,
    file_id: UUID,
    user_id: UUID,
    analysis_type: Optional[str] = None,
) -> AnalysisJob:
    """Create an AnalysisJob and dispatch the Celery task."""
    from app.tasks.analysis_tasks import run_analysis_task

    job = AnalysisJob(
        file_id=file_id,
        user_id=user_id,
        analysis_type=analysis_type or "unknown",
        status="queued",
        progress_pct=0,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    run_analysis_task.delay(str(job.id))
    return job


async def get_job(db: AsyncSession, job_id: UUID, user_id: UUID) -> AnalysisJob:
    """Fetch a single job, verifying ownership."""
    result = await db.execute(
        select(AnalysisJob).where(
            AnalysisJob.id == job_id,
            AnalysisJob.user_id == user_id,
        )
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


async def get_user_jobs(
    db: AsyncSession,
    user_id: UUID,
    page: int = 1,
    per_page: int = 20,
    status_filter: Optional[str] = None,
) -> tuple:
    """Return paginated jobs for a user. Returns (items, total)."""
    q = select(AnalysisJob).where(AnalysisJob.user_id == user_id)
    if status_filter:
        q = q.where(AnalysisJob.status == status_filter)

    count_result = await db.execute(
        select(func.count()).select_from(q.subquery())
    )
    total = count_result.scalar_one()

    offset = (page - 1) * per_page
    jobs_result = await db.execute(
        q.order_by(AnalysisJob.created_at.desc()).limit(per_page).offset(offset)
    )
    jobs = jobs_result.scalars().all()
    return jobs, total


async def cancel_job(db: AsyncSession, job: AnalysisJob) -> AnalysisJob:
    """Cancel a queued or running job (job already fetched by caller)."""
    if job.status not in ("queued", "running"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot cancel job with status '{job.status}'",
        )
    job.status = "failed"
    job.error_message = "Cancelled by user"
    await db.commit()
    await db.refresh(job)
    return job


def _extract_recommendations(text: str) -> str:
    """Extract the Breeding Recommendations section from interpretation."""
    if "Breeding Recommendations" in text:
        idx = text.index("Breeding Recommendations")
        return text[idx:]
    return ""
