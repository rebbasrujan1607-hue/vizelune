"""Shared experiment boundaries around the Phase 3 interchange contracts."""
from dataclasses import dataclass, field
from pathlib import Path
from subprocess import SubprocessError
from time import perf_counter_ns
from uuid import UUID, uuid4
from zipfile import BadZipFile

from ..contracts.assets import AssetSpec, StorageReference
from ..contracts.common import Provenance, SourceReference, TargetRef
from ..contracts.engines import (
    AssetOutput, EngineError, EngineRequest, EngineResponse, ExecutionMetadata,
    MetadataOutput, ReportOutput, SpecificationOutput,
)


class ExperimentError(ValueError):
    def __init__(self, message, category="invalid_request"):
        super().__init__(message)
        self.category = category


@dataclass
class Context:
    root: Path
    files: dict[str, Path] = field(default_factory=dict)
    created: list[Path] = field(default_factory=list)
    published: dict[str, Path] = field(default_factory=dict)
    job_id: UUID | None = None

    def __post_init__(self):
        self.root = self.root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def source(self, key):
        if key not in self.files:
            raise ExperimentError("Unknown experiment input")
        path = self.files[key].resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            raise ExperimentError("Input must be a file inside the experiment directory")
        if path.stat().st_size > 100_000_000:
            raise ExperimentError("Input exceeds experiment size limit")
        return path

    def destination(self, suffix):
        if not suffix.isalnum() or len(suffix) > 12:
            raise ExperimentError("Invalid output format")
        path = self.root / (uuid4().hex + "." + suffix)
        self.created.append(path)
        return path


@dataclass
class Result:
    response: EngineResponse
    data: object
    assets: list[AssetSpec]
    paths: dict[str, Path]


def run(request: EngineRequest, context: Context, capability: str, operation):
    """Run one explicitly selected experiment; never dispatch from user input."""
    start = perf_counter_ns()
    created_before = len(context.created)
    assets, paths = [], {}

    def publish(path, category, media_format, content_type, dimensions=None, sources=None):
        if not path.resolve().is_relative_to(context.root) or not path.is_file():
            raise ExperimentError("Output was not created")
        aid = "asset_" + uuid4().hex
        refs = sources if sources is not None else [SourceReference(source_id=s) for s in
                                                   getattr(request.payload, "source_ids", [])]
        asset = AssetSpec(
            contract_version="1.0.0", asset_id=aid, job_id=request.job_id,
            category=category, provenance=Provenance(origin="generated", sources=refs),
            source_id=refs[0].source_id if len(refs) == 1 else None,
            producing_engine_id=request.engine_id, producing_request_id=request.request_id,
            media_format=media_format, content_type=content_type,
            storage_reference=StorageReference(key=aid), size_bytes=path.stat().st_size,
            dimensions=dimensions,
        )
        assets.append(asset)
        paths[aid] = path
        context.published[aid] = path
        return aid

    try:
        if context.job_id is None:
            context.job_id = request.job_id
        if context.job_id != request.job_id:
            raise ExperimentError("Request belongs to a different experiment job")
        if request.capability != capability:
            raise ExperimentError("Unsupported capability", "unsupported_capability")
        data = operation(request, context, publish)
        ids = [a.asset_id for a in assets]
        if request.output_kind == "asset":
            output = AssetOutput(kind="asset", asset_ids=ids)
        elif request.output_kind == "specification":
            output = SpecificationOutput(kind="specification", targets=[
                TargetRef(kind="engine_output", id=request.request_id)])
        elif request.output_kind == "report":
            report = data.get("report") if request.capability == "validation_report" else None
            output = ReportOutput(
                kind="report", summary="Experimental result available in structured output",
                validation_ids=[report["validation_id"]] if report else [],
                issue_ids=[i["issue_id"] for i in report["issues"]] if report else [],
            )
        else:
            output = MetadataOutput(kind="metadata", label="Experimental render manifest", asset_ids=ids)
        response = EngineResponse(
            contract_version="1.0.0", request_id=request.request_id, engine_id=request.engine_id,
            status="succeeded", output=output, asset_ids=ids,
            validation_evidence=[report["validation_id"]] if request.capability == "validation_report" and report else [],
            execution_metadata=ExecutionMetadata(elapsed_us=(perf_counter_ns()-start)//1000),
        )
        return Result(response, data, assets, paths)
    except ExperimentError as exc:
        category, message = exc.category, str(exc)
    except ImportError as exc:
        category, message = "missing_dependency", "Optional experiment dependency is unavailable"
    except (TypeError, KeyError, IndexError) as exc:
        category, message = "invalid_request", "Invalid experiment input"
    except (OSError, ValueError, RuntimeError, SubprocessError, BadZipFile) as exc:
        category, message = "execution_failed", type(exc).__name__ + " during experiment"
    for path in context.created[created_before:]:
        path.unlink(missing_ok=True)
    for aid in paths:
        context.published.pop(aid, None)
    del context.created[created_before:]
    response = EngineResponse(
        contract_version="1.0.0", request_id=request.request_id, engine_id=request.engine_id,
        status=category, error=EngineError(category=category, code="experiment_error",
                                           message=message, retryable=False),
        execution_metadata=ExecutionMetadata(elapsed_us=(perf_counter_ns()-start)//1000),
    )
    return Result(response, None, [], {})
