from pathlib import PurePath

from backend.app.core.config import Settings
from backend.app.core.errors import APIError
from backend.app.core.input_limits import INPUT_LIMITS

ALLOWED_EXTENSIONS = frozenset(INPUT_LIMITS["allowedExtensions"])

SIGNATURES: dict[str, tuple[bytes, int] | str] = {
    ".pdf": (b"%PDF-", 0),
    ".doc": (bytes.fromhex("D0CF11E0A1B11AE1"), 0),
    ".ppt": (bytes.fromhex("D0CF11E0A1B11AE1"), 0),
    ".docx": (b"PK\x03\x04", 0),
    ".pptx": (b"PK\x03\x04", 0),
    ".png": (bytes.fromhex("89504E470D0A1A0A"), 0),
    ".jpg": (bytes.fromhex("FFD8FF"), 0),
    ".jpeg": (bytes.fromhex("FFD8FF"), 0),
    ".webp": "webp",
    ".bmp": (b"BM", 0),
}

NON_TEXT_BINARY_PREFIXES = (
    b"MZ",  # Windows PE / DOS executable
    b"\x7fELF",  # ELF executable or shared object
    b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",  # 32-bit Mach-O
    b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe",  # 64-bit Mach-O
    b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca",  # Java class / universal binary
    b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08",  # ZIP containers
    b"7z\xbc\xaf\x27\x1c", b"Rar!\x1a\x07", b"\x1f\x8b", b"\xfd7zXZ", b"BZh",
)


def validate_fields(explanation: str | None, instructions: str | None, settings: Settings):
    if explanation is None:
        raise APIError(422, "missing_explanation", "A pasted explanation is required.")
    if not explanation.strip():
        raise APIError(422, "empty_explanation", "The explanation cannot be empty or whitespace only.")
    if len(explanation) > settings.max_explanation_codepoints:
        raise APIError(422, "explanation_too_long", f"The explanation exceeds {settings.max_explanation_codepoints:,} Unicode code points.")
    if instructions is not None and len(instructions) > settings.max_instructions_codepoints:
        raise APIError(422, "instructions_too_long", f"Additional instructions exceed {settings.max_instructions_codepoints:,} Unicode code points.")


def safe_extension(filename: str | None) -> str:
    if not filename:
        raise APIError(422, "invalid_filename", "Every attachment must have a filename.")
    # Multipart filenames are treated as metadata only. Strip both path styles.
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if not basename:
        raise APIError(422, "invalid_filename", "Every attachment must have a filename.")
    extension = PurePath(basename).suffix.lower()
    if extension[1:] not in ALLOWED_EXTENSIONS:
        raise APIError(415, "unsupported_file_type", f"{basename}: this file type is not supported.")
    return extension


def validate_file_prefix(extension: str, prefix: bytes) -> None:
    signature = SIGNATURES.get(extension)
    if signature is None:
        if any(prefix.startswith(magic) for magic in NON_TEXT_BINARY_PREFIXES):
            raise APIError(415, "invalid_file_content", f"The {extension} attachment contains a binary format that is not allowed for this file type.")
        if b"\x00" in prefix:
            raise APIError(415, "invalid_file_content", f"The {extension} attachment does not look like a text file.")
        return
    if signature == "webp":
        valid = len(prefix) >= 12 and prefix[:4] == b"RIFF" and prefix[8:12] == b"WEBP"
    else:
        expected, offset = signature
        valid = prefix[offset : offset + len(expected)] == expected
    if not valid:
        raise APIError(415, "invalid_file_signature", f"The {extension} attachment has an invalid file signature.")
