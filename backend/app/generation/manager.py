"""Single local worker with bounded admission and explicit persistent transitions."""
import asyncio
import json
import shutil
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from ..ai.errors import AIError

from ..models import GenerationJob, GenerationOutput
from .pipeline import GenerationError
from .runner import generate

TRANSITIONS = {"accepted": {"queued", "cancelled", "failed"}, "queued": {"processing", "cancelled", "failed"},
               "processing": {"completed", "failed", "cancelled"}, "completed": set(), "failed": set(), "cancelled": set()}


class JobManager:
    def __init__(self, sessions, settings):
        self.sessions, self.settings = sessions, settings
        self.queue = asyncio.Queue(maxsize=8)
        self.events = {}
        self.worker = None

    def transition(self, job_id, status, stage, progress, error=None, report=None, video=None):
        with self.sessions() as db:
            job = db.get(GenerationJob, job_id)
            out = db.get(GenerationOutput, job_id)
            if not job or not out or status not in TRANSITIONS.get(job.status, set()):
                raise ValueError("Invalid job transition")
            job.status, job.error_message = status, error
            out.stage, out.progress = stage, progress
            if report is not None:
                out.report_json = json.dumps(report, ensure_ascii=False)
            if video is not None:
                out.video_path = video
            db.commit()

    def progress(self, job_id, stage, progress):
        with self.sessions() as db:
            out = db.get(GenerationOutput, job_id)
            if out and progress >= out.progress:
                out.stage, out.progress = stage, progress
                db.commit()

    async def start(self):
        # Old Phase 2 accepted jobs have no output row and are never replayed.
        with self.sessions() as db:
            interrupted = list(db.scalars(select(GenerationJob.id).join(GenerationOutput).where(
                GenerationJob.status.in_(["accepted", "queued", "processing"]))))
        for job_id in interrupted:
            self.clean_interrupted(job_id)
            self.transition(job_id, "failed", "interrupted", 0, "Local generation was interrupted. Submit a new request.")
        self.worker = asyncio.create_task(self.work())

    def clean_interrupted(self, job_id):
        # Only remove temporary paths belonging to a known interrupted job.
        try:
            if str(UUID(job_id)) != job_id:
                return
        except ValueError:
            return
        root = self.settings.storage_dir.resolve()
        runs, videos = root / "generation_runs", root / "videos"
        candidates = [runs / job_id] if runs.resolve().is_relative_to(root) else []
        if videos.is_dir() and videos.resolve().is_relative_to(root):
            candidates.extend(videos.glob(f".delivery-{job_id}-*"))
        for path in candidates:
            if path.is_dir() and not path.is_symlink() and path.resolve().is_relative_to(root):
                shutil.rmtree(path, ignore_errors=True)

    def submit(self, job_id):
        if self.queue.full():
            return False
        self.transition(job_id, "queued", "queued", 0)
        self.events[job_id] = asyncio.Event()
        self.queue.put_nowait(job_id)
        return True

    def cancel(self, job_id):
        event = self.events.get(job_id)
        if not event:
            return False
        event.set()
        return True

    async def work(self):
        while True:
            job_id = await self.queue.get()
            event = self.events[job_id]
            try:
                if event.is_set():
                    self.transition(job_id, "cancelled", "cancelled", 0)
                    continue
                self.transition(job_id, "processing", "starting", 1)
                with self.sessions() as db:
                    job = db.get(GenerationJob, job_id)
                    explanation, instructions = job.explanation, job.instructions
                    attachments = []
                    root = self.settings.storage_dir.resolve()
                    for a in job.attachments:
                        path = (root / a.storage_path).resolve()
                        if not path.is_relative_to(root / "uploads" / job_id):
                            raise GenerationError("Invalid stored attachment location.")
                        attachments.append({"id": a.id, "name": a.original_filename, "extension": a.file_type, "path": path})
                async def progress(stage, percent):
                    self.progress(job_id, stage, percent)
                # Paid direction is available only for an operator's exact,
                # single-use source grant. API callers cannot enable it.
                from ..ai.creative_authorization import authorized_direction
                from ..intelligence.models import IntelligenceInput
                from ..orchestration.registry import registry
                data = IntelligenceInput(job_id=UUID(job_id), explanation=explanation,
                                         instructions=instructions or "", language="en-US")
                snapshot = registry()
                grant = await asyncio.to_thread(authorized_direction, data, snapshot) if not attachments else None
                if grant:
                    from ..intelligence.creative_service import generate_with_direction
                    report, usage = await generate_with_direction(data, [], root, event, progress, snapshot, *grant)
                    report["creative_direction"] = {"model": usage.model, "reservation_id": usage.reservation_id,
                                                    "estimated_cost_nanos": usage.estimated_cost_nanos}
                else:
                    report = await generate(job_id, explanation, instructions, attachments, root, event, progress)
                if event.is_set():
                    raise asyncio.CancelledError()
                self.transition(job_id, "completed", "completed", 100, report=report, video=f"videos/{job_id}/video.mp4")
            except asyncio.CancelledError:
                self.transition(job_id, "cancelled", "cancelled", 0, "Generation was cancelled.")
                if asyncio.current_task().cancelling():
                    raise
            except GenerationError as exc:
                self.transition(job_id, "failed", "failed", 0, str(exc), report=getattr(exc, "report", None))
            except AIError as exc:
                diagnostic = {"code": exc.code}
                if exc.diagnostic:
                    diagnostic.update(exc.diagnostic)
                self.transition(job_id, "failed", "failed", 0, "Creative direction was rejected.",
                                report={"creative_rejection": diagnostic})
            except Exception:
                self.transition(job_id, "failed", "failed", 0, "Local generation failed. Check local tools and input structure.")
            finally:
                self.events.pop(job_id, None)
                self.queue.task_done()

    async def stop(self):
        for event in self.events.values():
            event.set()
        if self.worker:
            try:
                await asyncio.wait_for(self.queue.join(), 15)
            except TimeoutError:
                pass
            self.worker.cancel()
            await asyncio.gather(self.worker, return_exceptions=True)
