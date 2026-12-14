import codecs
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from backend.app.core.config import Settings
from backend.app.core.errors import APIError
from backend.app.services.validation import safe_extension, validate_file_prefix


@dataclass(frozen=True)
class StoredAttachment:
    original_filename: str
    stored_filename: str
    extension: str
    size: int
    relative_path: str


async def store_uploads(files: list[UploadFile], job_id: str, settings: Settings) -> tuple[Path | None, list[StoredAttachment]]:
    if not files:
        return None, []
    upload_root = settings.uploads_dir.resolve()
    upload_root.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp_dir = upload_root / f".{job_id}.tmp"
    final_dir = upload_root / job_id
    temp_dir.mkdir(mode=0o700, exist_ok=False)
    stored: list[StoredAttachment] = []
    total = 0
    moved_final = False

    try:
        for upload in files:
            original = upload.filename or ""
            extension = safe_extension(original)
            stored_name = f"{uuid4().hex}{extension}"
            destination = temp_dir / stored_name
            prefix = bytearray()
            size = 0
            prefix_checked = False
            text_decoder = None if extension in {".pdf", ".doc", ".ppt", ".docx", ".pptx", ".png", ".jpg", ".jpeg", ".webp", ".bmp"} else codecs.getincrementaldecoder("utf-8")("strict")

            with destination.open("xb") as output:
                while chunk := await upload.read(settings.upload_chunk_bytes):
                    size += len(chunk)
                    total += len(chunk)
                    if size > settings.max_file_bytes:
                        raise APIError(413, "file_too_large", f"{original}: attachments must be no larger than {settings.max_file_bytes:,} bytes.")
                    if total > settings.max_total_file_bytes:
                        raise APIError(413, "attachments_too_large", f"Combined attachments cannot exceed {settings.max_total_file_bytes:,} bytes.")
                    if len(prefix) < 16:
                        prefix.extend(chunk[: 16 - len(prefix)])
                    if not prefix_checked and len(prefix) >= 16:
                        validate_file_prefix(extension, bytes(prefix))
                        prefix_checked = True
                    output.write(chunk)
                    if text_decoder is not None:
                        if b"\x00" in chunk:
                            raise APIError(415, "invalid_text_content", f"{original}: text attachments cannot contain NUL bytes.")
                        try:
                            text_decoder.decode(chunk)
                        except UnicodeDecodeError as exc:
                            raise APIError(415, "invalid_text_encoding", f"{original}: text attachments must use UTF-8 encoding.") from exc

                if size == 0:
                    raise APIError(422, "empty_attachment", f"{original}: empty attachments are not allowed.")
                if not prefix_checked:
                    validate_file_prefix(extension, bytes(prefix))
                if text_decoder is not None:
                    try:
                        text_decoder.decode(b"", final=True)
                    except UnicodeDecodeError as exc:
                        raise APIError(415, "invalid_text_encoding", f"{original}: text attachments must use UTF-8 encoding.") from exc

            stored.append(
                StoredAttachment(
                    original_filename=Path(original.replace("\\", "/")).name,
                    stored_filename=stored_name,
                    extension=extension[1:],
                    size=size,
                    relative_path=f"uploads/{job_id}/{stored_name}",
                )
            )

        if final_dir.exists():
            raise FileExistsError("The job storage directory already exists.")
        os.rename(temp_dir, final_dir)
        moved_final = True
        return final_dir, stored
    except BaseException:
        shutil.rmtree(temp_dir, ignore_errors=True)
        if moved_final:
            shutil.rmtree(final_dir, ignore_errors=True)
        raise
