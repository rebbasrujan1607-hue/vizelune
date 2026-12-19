from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator


class JobSubmissionFields(BaseModel):
    explanation: str
    instructions: str | None = None

    @field_validator("explanation")
    @classmethod
    def explanation_is_present(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A non-empty explanation is required.")
        return value


class AttachmentDetails(BaseModel):
    id: UUID
    filename: str
    file_type: str
    file_size: int
    created_at: datetime


class JobCreated(BaseModel):
    job_id: UUID
    status: str
    message: str
    generation_available: bool = False


class JobDetails(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: UUID
    status: str
    created_at: datetime
    updated_at: datetime
    attachments: list[AttachmentDetails]
    generation_available: bool = False
    error_message: str | None = None
    progress: int | None = None
    stage: str | None = None
    video_url: str | None = None
    diagnostics: list[str] = []
