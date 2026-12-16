"""Run scoped files. Publish only checked worker outputs; never alter source files."""
import hashlib
import shutil
from pathlib import Path
from uuid import uuid4

from ..contracts.assets import AssetSpec
from ..contracts.engines import ASSET_CATEGORIES


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def copy_bounded(source, destination, limit):
    size = 0
    created = False
    try:
        with source.open("rb") as src, destination.open("xb") as out:
            created = True
            for block in iter(lambda: src.read(1024 * 1024), b""):
                size += len(block)
                if size > limit:
                    raise ValueError("File exceeds storage limit")
                out.write(block)
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise


def check_signature(path, asset):
    if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
        raise ValueError("Missing or empty output")
    with path.open("rb") as f:
        head = f.read(512)
    fmt = asset.media_format
    checks = {
        "png": head.startswith(b"\x89PNG\r\n\x1a\n"), "wav": head[:4] == b"RIFF" and head[8:12] == b"WAVE",
        "mp4": head[4:8] == b"ftyp", "svg": b"<svg" in head,
        "html": head.lstrip().lower().startswith(b"<!doctype html"),
        "json": head.lstrip().startswith((b"{", b"[")), "srt": b"-->" in head,
        "vtt": head.startswith(b"WEBVTT"), "jpeg": head.startswith(b"\xff\xd8"),
        "webp": head[:4] == b"RIFF" and head[8:12] == b"WEBP", "jpg": head.startswith(b"\xff\xd8"),
    }
    if fmt not in checks or not checks[fmt] or path.stat().st_size != asset.size_bytes:
        raise ValueError("Output signature or size mismatch")


class Assets:
    def __init__(self, base, run_id, job_id, limits):
        base = Path(base).resolve()
        base.mkdir(parents=True, exist_ok=True)
        self.root = base / str(run_id)
        self.root.mkdir(exist_ok=False, mode=0o700)
        self.job_id, self.limits = job_id, limits
        self.files, self.records, self.generated = {}, {}, set()
        self.task_outputs = {}

    def usage(self):
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file() and not p.is_symlink())

    def register_source(self, source_id, path):
        import re
        if not re.fullmatch(r"(src|asset)_[a-z0-9][a-z0-9_]{0,63}", source_id) or source_id in self.files:
            raise ValueError("Invalid or duplicate source identifier")
        path = Path(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_size > min(self.limits.file_bytes, 100_000_000):
            raise ValueError("Invalid source file")
        if self.usage() + path.stat().st_size > self.limits.disk_bytes:
            raise ValueError("Run storage limit exceeded")
        folder = self.root / "sources"
        folder.mkdir(exist_ok=True)
        suffix = path.suffix.lower()
        if suffix not in {".pdf", ".pptx", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            raise ValueError("Unsupported source format")
        dest = folder / (uuid4().hex + suffix)
        copy_bounded(path, dest, min(self.limits.file_bytes, self.limits.disk_bytes - self.usage(), 100_000_000))
        self.files[source_id] = dest
        self.records[source_id] = {"asset_id": source_id, "kind": "source", "size_bytes": dest.stat().st_size,
                                   "sha256": digest(dest), "storage_path": str(dest.relative_to(self.root))}

    def prepare(self, task_id, attempt, allowed):
        import re
        if not re.fullmatch(r"req_[a-z0-9][a-z0-9_]{0,63}", task_id):
            raise ValueError("Invalid task identifier")
        folder = self.root / "tasks" / task_id / str(attempt)
        folder.mkdir(parents=True, exist_ok=False, mode=0o700)
        try:
            return self._inputs(folder, allowed)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise

    def _inputs(self, folder, allowed):
        inputs = folder / "inputs"
        inputs.mkdir()
        files = {}
        for key in sorted(allowed):
            if key not in self.files:
                raise FileNotFoundError("Required asset unavailable")
            src = self.files[key]
            if not src.resolve().is_relative_to(self.root) or src.is_symlink():
                raise ValueError("Invalid asset location")
            if digest(src) != self.records[key]["sha256"]:
                raise ValueError("Asset integrity mismatch")
            if self.usage() + src.stat().st_size > self.limits.disk_bytes:
                raise ValueError("Run storage limit exceeded")
            dest = inputs / (key + src.suffix)
            copy_bounded(src, dest, min(self.limits.file_bytes, self.limits.disk_bytes - self.usage()))
            files[key] = str(dest.relative_to(folder))
        return folder, files

    def publish(self, task, folder, body):
        assets = [AssetSpec.model_validate(a) for a in body["assets"]]
        if set(body["paths"]) != {a.asset_id for a in assets}:
            raise ValueError("Asset list mismatch")
        pending = []
        for asset in assets:
            categories = ASSET_CATEGORIES.get(task.request.capability, set()) | {
                "source_inventory": {"image"}, "source_asset_specification": {"image"},
                "render_manifest": {"video_segment"}
            }.get(task.request.capability, set())
            if (asset.job_id != self.job_id or asset.producing_request_id != task.task_id
                    or asset.producing_engine_id != task.request.engine_id or asset.asset_id in self.files
                    or asset.category not in categories):
                raise ValueError("Invalid asset provenance")
            rel = Path(body["paths"][asset.asset_id])
            path = (folder / rel).resolve()
            if rel.is_absolute() or not path.is_relative_to(folder) or path.is_relative_to(folder / "inputs"):
                raise ValueError("Unsafe output path")
            if path.stat().st_size > self.limits.file_bytes:
                raise ValueError("Asset exceeds file limit")
            check_signature(path, asset)
            pending.append((asset, path, digest(path)))
        if self.usage() > self.limits.disk_bytes:
            raise ValueError("Run storage limit exceeded")
        for asset, path, sha in pending:
            self.files[asset.asset_id] = path
            self.generated.add(asset.asset_id)
            self.records[asset.asset_id] = {"asset_id": asset.asset_id, "kind": "generated",
                "size_bytes": asset.size_bytes, "sha256": sha, "producer_task": task.task_id,
                "storage_path": str(path.relative_to(self.root)),
                "metadata": asset.model_dump(mode="json")}
        return [a.asset_id for a in assets]

    def clean_attempt(self, folder, success):
        if not folder.resolve().is_relative_to(self.root / "tasks"):
            raise ValueError("Unsafe cleanup")
        if not success:
            shutil.rmtree(folder, ignore_errors=True)
        else:
            shutil.rmtree(folder / "inputs", ignore_errors=True)
            for name in ("request.json", "result.json"):
                (folder / name).unlink(missing_ok=True)
