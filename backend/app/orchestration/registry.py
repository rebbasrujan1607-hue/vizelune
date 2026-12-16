"""Allowlisted runtime inventory; installation and experimental maturity are independent."""
import importlib.util
import shutil
from pathlib import Path

from pydantic import Field

from ..capability_catalog import catalog_digest, load_catalog
from ..contracts.common import Model
from ..contracts.engines import BINDINGS
from ..contracts.strategies import CapabilityId

ROOT = Path(__file__).resolve().parents[3]
NODE = ROOT / "experiments/node/node_modules"
MODEL = ROOT / "storage/experiments/models/kokoro"
PY_MODULES = {"pypdf", "pptx", "PIL", "tree_sitter", "tree_sitter_python", "tree_sitter_java",
              "tree_sitter_c", "tree_sitter_cpp", "sympy", "numpy", "kokoro", "espeakng_loader", "en_core_web_sm",
              "pypdfium2", "markdown_it"}
BINARIES = {"node", "ffmpeg", "ffprobe", "tesseract"}
NODE_PACKAGES = {"remotion", "@viz-js/viz", "shiki", "katex", "@remotion/renderer"}


def dependency_present(name):
    kind, _, key = name.partition(":")
    if kind == "python" and key in PY_MODULES:
        return importlib.util.find_spec(key) is not None
    if kind == "bin" and key in BINARIES:
        return shutil.which(key) is not None
    if kind == "node" and key in NODE_PACKAGES:
        return (NODE / key / "package.json").is_file()
    if name == "model:kokoro":
        return all((MODEL / p).is_file() for p in ("config.json", "kokoro-v1_0.pth", "voices/af_heart.pt"))
    raise ValueError("Unrecognized dependency in catalog")


class Registration(Model):
    capability: CapabilityId
    engine_id: str
    name: str
    request_type: str
    response_type: str
    contract_version: str
    input_formats: list[str]
    output_formats: list[str]
    safety: list[str]
    conditional_dependencies: dict[str, list[str]]
    maturity: str
    installed: bool
    available: bool
    missing_dependencies: list[str]
    dependencies: list[str]
    resource: str
    timeout_seconds: int
    max_attempts: int
    retryable: list[str]
    validation: list[str]
    limitations: list[str]
    adapter_version: str
    mode: str
    paid: bool


class Snapshot(Model):
    catalog_digest: str
    snapshot_id: str
    reference: bool = False
    entries: dict[str, Registration] = Field(default_factory=dict)

    def available_capabilities(self):
        return {k for k, v in self.entries.items() if v.available}


def registry(reference=False):
    import hashlib
    import json
    catalog = load_catalog()
    entries = {}
    for cap, spec in sorted(catalog["adapters"].items()):
        engine, payload, output = BINDINGS[cap]
        if engine != spec["engine_id"] or cap not in catalog["engines"][engine]["capabilities"] or spec["paid"]:
            raise ValueError("Invalid adapter registration")
        missing = [] if reference else [d for d in spec["dependencies"] if not dependency_present(d)]
        entries[cap] = Registration(capability=cap, name=catalog["engines"][engine]["name"],
                                    request_type=payload, response_type=output, installed=not missing,
                                    available=not missing, missing_dependencies=missing, **spec)
    digest = catalog_digest()
    identity = json.dumps({"catalog": digest, "reference": reference,
                           "entries": {k: v.model_dump() for k, v in entries.items()}}, sort_keys=True)
    return Snapshot(catalog_digest=digest, snapshot_id=hashlib.sha256(identity.encode()).hexdigest()[:20],
                    reference=reference, entries=entries)


def verify_snapshot(snapshot):
    expected = registry(reference=snapshot.reference)
    if snapshot != expected:
        raise ValueError("Capability snapshot is stale or altered")


def validate_snapshot(snapshot):
    """Validate a saved planning snapshot without probing the current machine."""
    import hashlib
    import json
    reference = registry(reference=True)
    if snapshot.catalog_digest != reference.catalog_digest or set(snapshot.entries) != set(reference.entries):
        raise ValueError("Unknown capability catalog")
    for cap, entry in snapshot.entries.items():
        base = reference.entries[cap]
        runtime = {"installed", "available", "missing_dependencies"}
        if entry.model_dump(exclude=runtime) != base.model_dump(exclude=runtime):
            raise ValueError("Altered capability registration")
        if not set(entry.missing_dependencies) <= set(entry.dependencies) or (
            entry.installed != (not entry.missing_dependencies) or entry.available != entry.installed
        ):
            raise ValueError("Invalid availability")
    identity = json.dumps({"catalog": snapshot.catalog_digest, "reference": snapshot.reference,
                           "entries": {k: v.model_dump() for k, v in snapshot.entries.items()}}, sort_keys=True)
    if hashlib.sha256(identity.encode()).hexdigest()[:20] != snapshot.snapshot_id:
        raise ValueError("Invalid snapshot identity")
