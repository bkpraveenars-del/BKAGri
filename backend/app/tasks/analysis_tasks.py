"""Celery tasks for background analysis execution."""
import asyncio
import logging
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, name="run_analysis")
def run_analysis_task(self, job_id: str):
    """Background task that runs the full analysis pipeline for a job."""
    from app.database import AsyncSessionLocal
    from app.services.analysis_service import execute_analysis

    async def _run():
        async with AsyncSessionLocal() as db:
            await execute_analysis(job_id=job_id, db=db)

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"Analysis task failed for job {job_id}: {exc}", exc_info=True)
        raise self.retry(exc=exc, countdown=5, max_retries=1)
