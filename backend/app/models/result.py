import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Result(Base):
    __tablename__ = "results"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    stats_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    charts_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    interpretation_text: Mapped[str] = mapped_column(Text, nullable=False)
    recommendations: Mapped[str | None] = mapped_column(Text, nullable=True)
    export_word_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    export_pdf_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    export_excel_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    export_zip_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )

    job = relationship("AnalysisJob", back_populates="result")

    def __repr__(self) -> str:
        return f"<Result for job {self.job_id}>"
