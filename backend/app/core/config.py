import os
from dataclasses import dataclass
from pathlib import Path

from backend.app.core.input_limits import INPUT_LIMITS, PROJECT_ROOT


@dataclass(frozen=True)
class Settings:
    storage_dir: Path
    database_url: str
    max_file_bytes: int = INPUT_LIMITS["individualFileBytes"]
    max_total_file_bytes: int = INPUT_LIMITS["totalAttachmentBytes"]
    max_files: int = INPUT_LIMITS["maxAttachments"]
    max_explanation_codepoints: int = INPUT_LIMITS["explanationCodePoints"]
    max_instructions_codepoints: int = INPUT_LIMITS["instructionsCodePoints"]
    multipart_overhead_bytes: int = 1_000_000
    upload_chunk_bytes: int = 1024 * 1024
    generation_enabled: bool = False

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def max_request_body_bytes(self) -> int:
        # UTF-8 uses at most four bytes per Unicode code point. Multipart
        # overhead is budgeted separately, so 500 MB of files remains usable.
        return (
            self.max_total_file_bytes
            + self.max_explanation_codepoints * 4
            + self.max_instructions_codepoints * 4
            + self.multipart_overhead_bytes
        )

    @classmethod
    def from_environment(cls) -> "Settings":
        storage_dir = Path(os.getenv("VIZELUNE_STORAGE_DIR", PROJECT_ROOT / "storage")).expanduser()
        database_url = os.getenv(
            "VIZELUNE_DATABASE_URL",
            f"sqlite:///{(storage_dir / 'vizelune.sqlite3').resolve().as_posix()}",
        )
        return cls(storage_dir=storage_dir, database_url=database_url, generation_enabled=True)
