import asyncio
from io import BytesIO
import tracemalloc
from zipfile import ZIP_DEFLATED, ZipFile

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload

from backend.app.core.config import Settings
from backend.app.core.input_limits import INPUT_LIMITS
from backend.app.main import create_app
from backend.app.models import GenerationJob
from backend.app.services.validation import ALLOWED_EXTENSIONS


@pytest.fixture
def settings(tmp_path):
    return Settings(
        storage_dir=tmp_path / "storage",
        database_url=f"sqlite:///{(tmp_path / 'jobs.sqlite3').as_posix()}",
        multipart_overhead_bytes=2_000_000,
        upload_chunk_bytes=32,
    )


@pytest.fixture
def client(settings):
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def test_default_settings_match_approved_limits():
    defaults = Settings.from_environment()
    assert defaults.max_file_bytes == 100_000_000
    assert defaults.max_total_file_bytes == 500_000_000
    assert defaults.max_files == 20
    assert defaults.max_explanation_codepoints == 1_000_000
    assert defaults.max_instructions_codepoints == 10_000
    assert defaults.max_request_body_bytes == 505_040_000
    assert ALLOWED_EXTENSIONS == frozenset(INPUT_LIMITS["allowedExtensions"])


def post_job(client, data=None, files=()):
    parts = [(name, (None, value)) for name, value in (data or {}).items()]
    parts.extend(files)
    if not parts:
        return client.post(
            "/api/v1/jobs",
            content=b"--empty-boundary--\r\n",
            headers={"Content-Type": "multipart/form-data; boundary=empty-boundary"},
        )
    return client.post("/api/v1/jobs", files=parts)


def test_explanation_only_job_is_persisted_and_retrievable_after_restart(client, settings):
    explanation = "A structured explanation\nwith Markdown, \U0001f44b, and code: x += 1."
    response = post_job(client, {"explanation": explanation})
    assert response.status_code == 201
    accepted = response.json()
    assert accepted["status"] == "accepted"
    assert accepted["generation_available"] is False
    assert accepted["message"] == "Generation request received successfully."

    second_app = create_app(settings)
    with TestClient(second_app) as restarted_client:
        retrieved = restarted_client.get(f"/api/v1/jobs/{accepted['job_id']}")
        assert retrieved.status_code == 200
        job = retrieved.json()
        assert job["job_id"] == accepted["job_id"]
        assert job["status"] == "accepted"
        assert job["attachments"] == []
        assert job["generation_available"] is False
        assert job["created_at"].endswith(("Z", "+00:00"))
        assert job["updated_at"].endswith(("Z", "+00:00"))

    with client.app.state.session_factory() as session:
        persisted = session.get(GenerationJob, accepted["job_id"])
        assert persisted is not None
        assert persisted.explanation == explanation
        assert persisted.instructions is None


def test_database_tables_and_foreign_key_enforcement_are_configured(client):
    from sqlalchemy import inspect

    names = set(inspect(client.app.state.engine).get_table_names())
    assert names == {"generation_jobs", "attachments", "generation_outputs"}
    with client.app.state.engine.connect() as connection:
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1


def test_multiple_valid_attachments_are_streamed_and_metadata_is_returned(client, settings):
    response = post_job(
        client,
        {"explanation": "Explain the uploaded references.", "instructions": "Keep the examples concise."},
        [
            ("files", ("../notes.md", b"# Notes\nUTF-8 text", "application/octet-stream")),
            ("files", ("diagram.PNG", b"\x89PNG\r\n\x1a\ncontent", "text/plain")),
            ("files", ("report.pdf", b"%PDF-1.4\nreport", "text/plain")),
        ],
    )
    assert response.status_code == 201
    job_id = response.json()["job_id"]
    result = client.get(f"/api/v1/jobs/{job_id}")
    assert result.status_code == 200
    details = result.json()
    assert details["status"] == "accepted"
    assert {item["filename"] for item in details["attachments"]} == {"notes.md", "diagram.PNG", "report.pdf"}
    assert all("storage_path" not in item and "stored_filename" not in item for item in details["attachments"])

    files = list((settings.uploads_dir / job_id).iterdir())
    assert len(files) == 3
    assert all(path.is_file() for path in files)
    assert not any(".." in path.name for path in files)
    with client.app.state.session_factory() as session:
        persisted = session.get(GenerationJob, job_id)
        assert persisted is not None
        assert persisted.explanation == "Explain the uploaded references."
        assert persisted.instructions == "Keep the examples concise."


@pytest.mark.parametrize(
    ("data", "expected_code"),
    [
        ({}, "missing_explanation"),
        ({"explanation": "  \n\t"}, "empty_explanation"),
    ],
)
def test_missing_and_whitespace_explanations_are_rejected(client, data, expected_code):
    response = post_job(client, data)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == expected_code


def test_jobs_api_requires_multipart_form_data(client):
    response = client.post("/api/v1/jobs", json={"explanation": "This is not multipart."})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_multipart"


def test_approved_extension_allowlist_is_case_insensitive_and_rejects_archives(client):
    allowed = post_job(
        client, {"explanation": "Read this file."},
        [("files", ("SAMPLE.CSV", b"a,b\n1,2", "application/octet-stream"))],
    )
    assert allowed.status_code == 201

    for filename, payload in (
        ("payload.zip", b"PK\x03\x04data"),
        ("payload.tar", b"ustar"),
        ("payload.7z", b"7z\xbc\xaf\x27\x1c"),
        ("drawing.svg", b"<svg/>"),
        ("program.exe", b"MZ\x90\x00"),
    ):
        unsupported = post_job(
            client, {"explanation": "Reject unapproved file formats."},
            [("files", (filename, payload, "application/octet-stream"))],
        )
        assert unsupported.status_code == 415
        assert unsupported.json()["error"]["code"] == "unsupported_file_type"


def test_every_approved_extension_accepts_a_representative_file(client):
    def office_package(member_name: str) -> bytes:
        buffer = BytesIO()
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as office:
            office.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            office.writestr(member_name, "<document>Vizelune fixture</document>")
        return buffer.getvalue()

    content = {
        "pdf": b"%PDF-1.7\nfixture",
        "doc": bytes.fromhex("D0CF11E0A1B11AE1") + b"fixture",
        "ppt": bytes.fromhex("D0CF11E0A1B11AE1") + b"fixture",
        "docx": office_package("word/document.xml"),
        "pptx": office_package("ppt/presentation.xml"),
        "png": bytes.fromhex("89504E470D0A1A0A") + b"fixture",
        "jpg": bytes.fromhex("FFD8FF") + b"fixture",
        "jpeg": bytes.fromhex("FFD8FF") + b"fixture",
        "webp": b"RIFF\x04\x00\x00\x00WEBPfixture",
        "bmp": b"BMfixture",
        "rtf": b"{\\rtf1 fixture}",
        "csv": b"name,value\nfixture,1\n",
        "json": b'{"fixture": true}',
        "ipynb": b'{"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}',
        "xml": b"<fixture/>",
        "yaml": b"fixture: true\n",
        "yml": b"fixture: true\n",
    }
    text_extensions = set(INPUT_LIMITS["allowedExtensions"]) - set(content) - {"ppt", "pptx", "doc", "docx", "pdf", "png", "jpg", "jpeg", "webp", "bmp"}
    for extension in text_extensions:
        content[extension] = b"fixture text\n"

    assert set(content) == set(INPUT_LIMITS["allowedExtensions"])
    for extension, bytes_ in content.items():
        response = post_job(
            client,
            {"explanation": f"Accept a {extension} resource."},
            [("files", (f"fixture.{extension}", bytes_, "application/octet-stream"))],
        )
        assert response.status_code == 201, f".{extension}: {response.text}"


def test_invalid_text_binary_and_unsafe_filename_metadata_are_rejected_or_sanitized(client):
    for name, prefix in (("program.py", b"MZ"), ("program.rs", b"\x7fELF"), ("notes.txt", b"PK\x03\x04")):
        binary = post_job(
            client, {"explanation": "Reject renamed binary content."},
            [("files", (name, prefix + b"ordinary ASCII bytes", "text/plain"))],
        )
        assert binary.status_code == 415
        assert binary.json()["error"]["code"] == "invalid_file_content"

    invalid_utf8 = post_job(
        client, {"explanation": "Reject non-UTF8 source."},
        [("files", ("source.rs", b"\xff\xfe", "text/plain"))],
    )
    assert invalid_utf8.status_code == 415
    assert invalid_utf8.json()["error"]["code"] == "invalid_text_encoding"

    accepted = post_job(
        client, {"explanation": "Normalize attachment names."},
        [
            ("files", ("../../same.txt", b"first", "text/plain")),
            ("files", ("same.txt", b"second", "text/plain")),
            ("files", ("資料.md", "notes".encode(), "text/markdown")),
        ],
    )
    assert accepted.status_code == 201
    details = client.get(f"/api/v1/jobs/{accepted.json()['job_id']}").json()
    assert [attachment["filename"] for attachment in details["attachments"]].count("same.txt") == 2
    assert "資料.md" in {attachment["filename"] for attachment in details["attachments"]}
    with client.app.state.session_factory() as session:
        job = session.scalar(
            select(GenerationJob)
            .where(GenerationJob.id == accepted.json()["job_id"])
            .options(selectinload(GenerationJob.attachments))
        )
        assert job is not None
        assert len({item.stored_filename for item in job.attachments}) == 3


def test_bad_signature_and_empty_files_are_rejected_and_cleaned_up(client, settings):
    bad_signature = post_job(
        client, {"explanation": "Inspect the image."},
        [("files", ("bad.png", b"not a png", "image/png"))],
    )
    assert bad_signature.status_code == 415
    assert bad_signature.json()["error"]["code"] == "invalid_file_signature"
    assert not list(settings.uploads_dir.glob("*"))

    empty = post_job(
        client, {"explanation": "Inspect the file."},
        [("files", ("empty.txt", b"", "text/plain"))],
    )
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "empty_attachment"
    assert not list(settings.uploads_dir.glob("*"))


def test_file_limit_and_attachment_count_are_enforced_with_small_test_settings(tmp_path):
    test_settings = Settings(
        storage_dir=tmp_path / "limited-storage",
        database_url=f"sqlite:///{(tmp_path / 'limited.sqlite3').as_posix()}",
        max_file_bytes=4,
        max_total_file_bytes=5,
        max_files=2,
        multipart_overhead_bytes=1_000_000,
        upload_chunk_bytes=2,
    )
    with TestClient(create_app(test_settings)) as test_client:
        too_large = post_job(
            test_client, {"explanation": "small"},
            [("files", ("five.txt", b"12345", "text/plain"))],
        )
        assert too_large.status_code == 413
        assert too_large.json()["error"]["code"] == "file_too_large"

        exact_file = post_job(
            test_client, {"explanation": "small"},
            [
                ("files", ("three.txt", b"123", "text/plain")),
                ("files", ("one.txt", b"1", "text/plain")),
            ],
        )
        assert exact_file.status_code == 201

        too_many = post_job(
            test_client, {"explanation": "small"},
            [
                ("files", ("a.txt", b"a", "text/plain")),
                ("files", ("b.txt", b"b", "text/plain")),
                ("files", ("c.txt", b"c", "text/plain")),
            ],
        )
        assert too_many.status_code == 413
        assert too_many.json()["error"]["code"] == "too_many_attachments"

        parser_limit = post_job(
            test_client, {"explanation": "small"},
            [("files", (f"{name}.txt", b"x", "text/plain")) for name in ("d", "e", "f", "g")],
        )
        assert parser_limit.status_code == 413
        assert parser_limit.json()["error"]["code"] == "too_many_attachments"
        job_directories = list(test_settings.uploads_dir.iterdir())
        assert len(job_directories) == 1
        assert not any(path.name.endswith(".tmp") for path in job_directories)


def test_combined_file_limit_is_enforced_independently(tmp_path):
    test_settings = Settings(
        storage_dir=tmp_path / "combined-storage",
        database_url=f"sqlite:///{(tmp_path / 'combined.sqlite3').as_posix()}",
        max_file_bytes=4,
        max_total_file_bytes=5,
        multipart_overhead_bytes=1_000_000,
        upload_chunk_bytes=2,
    )
    with TestClient(create_app(test_settings)) as test_client:
        exact_combined = post_job(
            test_client, {"explanation": "small"},
            [
                ("files", ("three.txt", b"123", "text/plain")),
                ("files", ("two.txt", b"45", "text/plain")),
            ],
        )
        assert exact_combined.status_code == 201

        response = post_job(
            test_client, {"explanation": "small"},
            [
                ("files", ("a.txt", b"123", "text/plain")),
                ("files", ("b.txt", b"456", "text/plain")),
            ],
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "attachments_too_large"
    assert len(list(test_settings.uploads_dir.iterdir())) == 1


def test_unicode_codepoint_and_instruction_limits_are_exact(tmp_path):
    test_settings = Settings(
        storage_dir=tmp_path / "text-storage",
        database_url=f"sqlite:///{(tmp_path / 'text.sqlite3').as_posix()}",
        max_explanation_codepoints=2,
        max_instructions_codepoints=1,
        multipart_overhead_bytes=100_000,
    )
    with TestClient(create_app(test_settings)) as test_client:
        exact = post_job(test_client, {"explanation": "🙂é", "instructions": "水"})
        assert exact.status_code == 201, exact.text
        over_explanation = post_job(test_client, {"explanation": "🙂éx"})
        assert over_explanation.status_code == 422
        assert over_explanation.json()["error"]["code"] == "explanation_too_long"
        over_instructions = post_job(test_client, {"explanation": "🙂", "instructions": "水火"})
        assert over_instructions.status_code == 422
        assert over_instructions.json()["error"]["code"] == "instructions_too_long"


def test_unknown_job_returns_404_and_job_ids_are_unique(client):
    first = post_job(client, {"explanation": "First explanation."}).json()
    second = post_job(client, {"explanation": "Second explanation."}).json()
    assert first["job_id"] != second["job_id"]
    missing = client.get("/api/v1/jobs/00000000-0000-0000-0000-000000000000")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "job_not_found"


def test_database_failure_removes_already_stored_files(client, settings, monkeypatch):
    class BrokenSession:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def add(self, _obj):
            pass

        def commit(self):
            raise SQLAlchemyError("database unavailable")

    monkeypatch.setattr(client.app.state, "session_factory", BrokenSession)
    response = post_job(
        client, {"explanation": "Persist this."},
        [("files", ("notes.txt", b"stored then cleaned", "text/plain"))],
    )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "database_failure"
    assert "database unavailable" not in response.text
    assert not list(settings.uploads_dir.glob("*"))


def test_storage_failure_returns_safe_error_without_persisting_a_job(client, settings, monkeypatch):
    async def fail_storage(*_args, **_kwargs):
        raise OSError("private storage location details")

    monkeypatch.setattr("backend.app.api.jobs.store_uploads", fail_storage)
    response = post_job(
        client, {"explanation": "Do not persist this partial request."},
        [("files", ("notes.txt", b"fixture", "text/plain"))],
    )
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "storage_failure"
    assert "private storage location details" not in response.text
    with client.app.state.session_factory() as session:
        assert session.scalar(select(GenerationJob)) is None


def test_duplicate_and_unexpected_form_fields_are_rejected_without_partial_jobs(client):
    duplicate = client.post(
        "/api/v1/jobs",
        files=[("explanation", (None, "first")), ("explanation", (None, "second"))],
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["error"]["code"] == "duplicate_fields"

    unexpected = client.post(
        "/api/v1/jobs",
        files=[("explanation", (None, "valid")), ("unexpected", (None, "extra"))],
    )
    assert unexpected.status_code == 422
    assert unexpected.json()["error"]["code"] == "unexpected_fields"

    with client.app.state.session_factory() as session:
        assert session.scalar(select(GenerationJob)) is None


def test_actual_body_limit_applies_without_content_length(tmp_path):
    test_settings = Settings(
        storage_dir=tmp_path / "body-storage",
        database_url=f"sqlite:///{(tmp_path / 'body.sqlite3').as_posix()}",
        max_explanation_codepoints=10,
        max_instructions_codepoints=2,
        max_total_file_bytes=10,
        multipart_overhead_bytes=8,
    )
    app = create_app(test_settings)
    boundary = "vizelune-boundary"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"explanation\"\r\n\r\n"
        + "x" * 80
        + f"\r\n--{boundary}--\r\n"
    ).encode()

    async def chunks():
        yield body[:30]
        yield body[30:]

    async def send_request():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as async_client:
                return await async_client.post(
                    "/api/v1/jobs",
                    content=chunks(),
                    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                )

    response = asyncio.run(send_request())
    assert "content-length" not in response.request.headers
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_valid_request_without_content_length_is_accepted(tmp_path):
    test_settings = Settings(
        storage_dir=tmp_path / "streamed-storage",
        database_url=f"sqlite:///{(tmp_path / 'streamed.sqlite3').as_posix()}",
        max_explanation_codepoints=10,
        max_instructions_codepoints=2,
        max_total_file_bytes=10,
        multipart_overhead_bytes=4096,
    )
    app = create_app(test_settings)
    boundary = "valid-stream-boundary"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"explanation\"\r\n\r\n"
        "A valid\r\n"
        f"--{boundary}--\r\n"
    ).encode()

    async def chunks():
        yield body[:11]
        yield body[11:]

    async def send_request():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as async_client:
                return await async_client.post(
                    "/api/v1/jobs",
                    content=chunks(),
                    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                )

    response = asyncio.run(send_request())
    assert "content-length" not in response.request.headers
    assert response.status_code == 201
    assert response.json()["status"] == "accepted"


def test_interrupted_multipart_upload_without_content_length_leaves_no_job_or_files(tmp_path):
    test_settings = Settings(
        storage_dir=tmp_path / "interrupted-storage",
        database_url=f"sqlite:///{(tmp_path / 'interrupted.sqlite3').as_posix()}",
        max_explanation_codepoints=10,
        max_instructions_codepoints=2,
        max_total_file_bytes=10,
        multipart_overhead_bytes=20,
    )
    app = create_app(test_settings)
    boundary = "interrupted-boundary"
    body = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"explanation\"\r\n\r\n"
        "small\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"large.txt\"\r\n"
        "Content-Type: text/plain\r\n\r\n"
        + ("x" * 512)
        + f"\r\n--{boundary}--\r\n"
    ).encode()

    async def chunks():
        for index in range(0, len(body), 96):
            yield body[index : index + 96]

    async def send_request():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as async_client:
                return await async_client.post(
                    "/api/v1/jobs",
                    content=chunks(),
                    headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
                )

    response = asyncio.run(send_request())
    assert "content-length" not in response.request.headers
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"
    assert not test_settings.uploads_dir.exists() or not list(test_settings.uploads_dir.iterdir())
    with app.state.session_factory() as session:
        assert session.scalar(select(GenerationJob)) is None


def test_declared_content_length_over_limit_is_rejected_before_parsing(client):
    response = client.post(
        "/api/v1/jobs",
        content=b"not read because the declaration is over the request cap",
        headers={
            "Content-Type": "multipart/form-data; boundary=unused",
            "Content-Length": str(client.app.state.settings.max_request_body_bytes + 1),
        },
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_concurrent_submissions_create_distinct_persisted_jobs(client):
    async def submit_many():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=client.app), base_url="http://test"
        ) as async_client:
            return await asyncio.gather(*(
                async_client.post(
                    "/api/v1/jobs",
                    files=[("explanation", (None, f"Concurrent explanation {index}"))],
                )
                for index in range(8)
            ))

    responses = asyncio.run(submit_many())
    assert all(response.status_code == 201 for response in responses)
    ids = [response.json()["job_id"] for response in responses]
    assert len(set(ids)) == len(ids)
    assert all(client.get(f"/api/v1/jobs/{job_id}").status_code == 200 for job_id in ids)


def test_actual_10mb_attachment_is_streamed_with_bounded_python_allocation(tmp_path):
    payload_size = 10_000_000
    source = tmp_path / "representative-large.pdf"
    with source.open("wb") as output:
        output.write(b"%PDF-1.7\n")
        block = b"x" * 1_000_000
        for _ in range((payload_size - 9) // len(block)):
            output.write(block)
        remainder = payload_size - output.tell()
        if remainder:
            output.write(b"x" * remainder)
    assert source.stat().st_size == payload_size

    test_settings = Settings(
        storage_dir=tmp_path / "large-storage",
        database_url=f"sqlite:///{(tmp_path / 'large.sqlite3').as_posix()}",
        max_file_bytes=payload_size,
        max_total_file_bytes=payload_size,
        multipart_overhead_bytes=250_000,
        upload_chunk_bytes=256 * 1024,
    )
    app = create_app(test_settings)

    async def send_large_file():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as async_client:
                with source.open("rb") as input_file:
                    return await async_client.post(
                        "/api/v1/jobs",
                        files=[
                            ("explanation", (None, "Store this representative large file.")),
                            ("files", ("representative-large.pdf", input_file, "application/pdf")),
                        ],
                    )

    tracemalloc.start()
    response = asyncio.run(send_large_file())
    _current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    assert response.status_code == 201, response.text
    details = response.json()
    assert details["status"] == "accepted"
    assert peak_bytes < payload_size, f"Python allocation peak {peak_bytes:,} exceeded the 10 MB input size."
    stored = list((test_settings.uploads_dir / details["job_id"]).iterdir())
    assert len(stored) == 1
    assert stored[0].stat().st_size == payload_size
