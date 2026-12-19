import shutil
import json
from datetime import timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.formparsers import MultiPartException
from starlette.datastructures import UploadFile

from backend.app.core.config import Settings
from backend.app.core.errors import APIError
from backend.app.models import Attachment, GenerationJob, GenerationOutput
from backend.app.schemas.jobs import AttachmentDetails, JobCreated, JobDetails, JobSubmissionFields
from backend.app.services.storage import store_uploads
from backend.app.services.validation import validate_fields

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


def _utc(value):
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _attachment_details(attachment: Attachment) -> AttachmentDetails:
    return AttachmentDetails(
        id=attachment.id,
        filename=attachment.original_filename,
        file_type=attachment.file_type,
        file_size=attachment.file_size,
        created_at=_utc(attachment.created_at),
    )


@router.post("", response_model=JobCreated, status_code=201)
async def create_job(request: Request) -> JobCreated:
    settings: Settings = request.app.state.settings
    if not request.headers.get("content-type", "").lower().startswith("multipart/form-data"):
        raise APIError(400, "invalid_multipart", "Submit jobs as multipart form data.")
    try:
        form = await request.form(
            max_files=settings.max_files + 1,
            max_fields=3,
            max_part_size=settings.max_explanation_codepoints * 4,
        )
    except MultiPartException as exc:
        raise APIError(413, "multipart_limit_exceeded", "The multipart request exceeds the allowed field or attachment count.") from exc
    except StarletteHTTPException as exc:
        if exc.status_code == 400:
            if "too many files" in str(exc.detail).lower():
                raise APIError(413, "too_many_attachments", f"No more than {settings.max_files} attachments are allowed.") from exc
            if "too many fields" in str(exc.detail).lower():
                raise APIError(413, "multipart_limit_exceeded", "The multipart request contains too many fields.") from exc
            raise APIError(400, "invalid_multipart", "The request body is not valid multipart form data.") from exc
        raise
    except (ValueError, AssertionError) as exc:
        raise APIError(400, "invalid_multipart", "The request body is not valid multipart form data.") from exc

    stored_dir = None
    try:
        allowed_fields = {"explanation", "instructions", "files"}
        unexpected = set(form.keys()) - allowed_fields
        if unexpected:
            raise APIError(422, "unexpected_fields", "The request contains unsupported form fields.")

        explanation_values = form.getlist("explanation")
        instruction_values = form.getlist("instructions")
        if len(explanation_values) > 1 or len(instruction_values) > 1:
            raise APIError(422, "duplicate_fields", "Explanation and instructions may each be provided only once.")
        raw_explanation = explanation_values[0] if explanation_values else None
        raw_instructions = instruction_values[0] if instruction_values else None
        if raw_explanation is not None and not isinstance(raw_explanation, str):
            raise APIError(422, "invalid_explanation", "The explanation must be submitted as text.")
        if raw_instructions is not None and not isinstance(raw_instructions, str):
            raise APIError(422, "invalid_instructions", "Additional instructions must be submitted as text.")

        try:
            payload = JobSubmissionFields.model_validate(
                {"explanation": raw_explanation, "instructions": raw_instructions}
            )
        except ValidationError as exc:
            if raw_explanation is None:
                raise APIError(422, "missing_explanation", "A pasted explanation is required.") from exc
            if isinstance(raw_explanation, str) and not raw_explanation.strip():
                raise APIError(422, "empty_explanation", "The explanation cannot be empty or whitespace only.") from exc
            raise APIError(422, "invalid_form", "The submitted explanation or instructions are invalid.") from exc
        validate_fields(payload.explanation, payload.instructions, settings)

        files = form.getlist("files")
        if any(not isinstance(item, UploadFile) for item in files):
            raise APIError(422, "invalid_attachment", "Every files field must contain an uploaded file.")
        if len(files) > settings.max_files:
            raise APIError(413, "too_many_attachments", f"No more than {settings.max_files} attachments are allowed.")

        job_id = str(uuid4())
        stored_dir, stored_files = await store_uploads(files, job_id, settings)
        job = GenerationJob(
            id=job_id,
            explanation=payload.explanation,
            instructions=payload.instructions,
            status="accepted",
        )
        for stored in stored_files:
            job.attachments.append(
                Attachment(
                    original_filename=stored.original_filename,
                    stored_filename=stored.stored_filename,
                    file_type=stored.extension,
                    file_size=stored.size,
                    storage_path=stored.relative_path,
                )
            )

        manager = getattr(request.app.state, "jobs", None)
        if manager and manager.queue.full():
            if stored_dir is not None:
                shutil.rmtree(stored_dir, ignore_errors=True)
            raise APIError(503, "queue_full", "The local generation queue is full. Try again later.")

        try:
            with request.app.state.session_factory() as session:
                session.add(job)
                if manager:
                    session.add(GenerationOutput(job_id=job_id, stage="queued", progress=0))
                session.commit()
        except SQLAlchemyError as exc:
            if stored_dir is not None:
                shutil.rmtree(stored_dir, ignore_errors=True)
            raise APIError(500, "database_failure", "The request could not be saved. Please try again.") from exc

        if manager:
            manager.submit(job_id)
        return JobCreated(
            job_id=UUID(job_id),
            status="accepted",
            message="Generation request received successfully.",
            generation_available=bool(manager),
        )
    except OSError as exc:
        if stored_dir is not None:
            shutil.rmtree(stored_dir, ignore_errors=True)
        raise APIError(500, "storage_failure", "Supporting resources could not be stored. Please try again.") from exc
    finally:
        await form.close()


@router.get("/{job_id}", response_model=JobDetails)
def get_job(job_id: UUID, request: Request) -> JobDetails:
    with request.app.state.session_factory() as session:
        job = session.scalar(
            select(GenerationJob)
            .where(GenerationJob.id == str(job_id))
            .options(selectinload(GenerationJob.attachments))
        )
        if job is None:
            raise APIError(404, "job_not_found", "No job was found for that ID.")
        output = session.get(GenerationOutput, str(job_id))
        report = json.loads(output.report_json) if output and output.report_json else {}
        return JobDetails(
            job_id=UUID(job.id),
            status=job.status,
            created_at=_utc(job.created_at),
            updated_at=_utc(job.updated_at),
            attachments=[_attachment_details(item) for item in job.attachments],
            generation_available=bool(request.app.state.settings.generation_enabled),
            error_message=job.error_message,
            progress=output.progress if output else None, stage=output.stage if output else None,
            video_url=f"/api/v1/jobs/{job_id}/video" if job.status == "completed" and output and output.video_path else None,
            diagnostics=report.get("intake_notes", []),
        )


@router.post("/{job_id}/cancel", status_code=202)
async def cancel_job(job_id: UUID, request: Request):
    manager = getattr(request.app.state, "jobs", None)
    if not manager or not manager.cancel(str(job_id)):
        raise APIError(409, "job_not_active", "This job is not active.")
    return {"message": "Cancellation requested."}


@router.get("/{job_id}/video")
def get_video(job_id: UUID, request: Request):
    with request.app.state.session_factory() as session:
        job = session.get(GenerationJob, str(job_id))
        output = session.get(GenerationOutput, str(job_id))
        if not job or not output or job.status != "completed" or not output.video_path:
            raise APIError(404, "video_not_found", "No completed video is available for this job.")
        root = request.app.state.settings.storage_dir.resolve()
        expected = root / "videos" / str(job_id) / "video.mp4"
        path = (root / output.video_path).resolve()
        if path != expected or not path.is_file() or path.is_symlink():
            raise APIError(404, "video_not_found", "The video is unavailable.")
        return FileResponse(path, media_type="video/mp4", filename="vizelune-explanation.mp4")
