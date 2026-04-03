from uuid import UUID

from pydantic import BaseModel


class ExportRequest(BaseModel):
    job_id: UUID
    formats: list[str]

    model_config = {"from_attributes": True}
