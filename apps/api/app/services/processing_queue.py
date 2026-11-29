from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import ProcessingJob
from app.models.processing import JOB_STATUSES

TERMINAL_STATUSES = {"succeeded", "failed", "cancelled", "blocked_dependency"}
TRANSITIONS = {
    "queued": {"downloading", "cancelled", "blocked_dependency", "failed"},
    "downloading": {"validating", "failed", "cancelled", "blocked_dependency"},
    "validating": {"preprocessing", "calculating", "publishing", "failed", "cancelled", "blocked_dependency"},
    "preprocessing": {"calculating", "failed", "cancelled", "blocked_dependency"},
    "calculating": {"publishing", "failed", "cancelled", "blocked_dependency"},
    "publishing": {"succeeded", "failed", "cancelled"},
}


def transition_job(job: ProcessingJob, next_status: str, *, progress: int | None = None, stage: str | None = None) -> None:
    if next_status not in JOB_STATUSES or next_status not in TRANSITIONS.get(job.status, set()):
        raise ValueError(f"Invalid processing-job transition: {job.status} -> {next_status}")
    job.status = next_status
    if progress is not None:
        if not 0 <= progress <= 100:
            raise ValueError("Progress must be between 0 and 100")
        job.progress_percent = progress
    if stage:
        job.current_stage = stage
    now = datetime.now(UTC)
    if next_status not in {"queued"}:
        job.last_heartbeat_at = now
    if next_status in TERMINAL_STATUSES:
        job.completed_at = now
        job.lease_owner = None
        job.lease_expires_at = None


def recover_expired_leases(session: Session, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    expired = list(
        session.scalars(
            select(ProcessingJob)
            .where(
                ProcessingJob.status.notin_(TERMINAL_STATUSES),
                ProcessingJob.lease_expires_at.is_not(None),
                ProcessingJob.lease_expires_at <= now,
            )
            .with_for_update(skip_locked=True)
        )
    )
    for job in expired:
        job.lease_owner = None
        job.lease_expires_at = None
        if job.attempt_count >= job.retry_limit:
            job.status = "failed"
            job.current_stage = "failed"
            job.error_category = "worker_lease_expired"
            job.error_detail = "Worker lease expired; retry limit reached"
            job.completed_at = now
        else:
            job.status = "queued"
            job.current_stage = "queued"
            job.error_category = "worker_lease_expired"
            job.error_detail = "Worker lease expired; queued for retry"
            job.available_at = now + timedelta(seconds=min(900, 2 ** job.attempt_count * 5))
    if expired:
        session.commit()
    return len(expired)


def claim_next_job(session: Session, worker_id: str, now: datetime | None = None) -> ProcessingJob | None:
    now = now or datetime.now(UTC)
    recover_expired_leases(session, now)
    job = session.scalar(
        select(ProcessingJob)
        .where(
            ProcessingJob.status == "queued",
            ProcessingJob.available_at <= now,
            ProcessingJob.cancellation_requested_at.is_(None),
        )
        .order_by(ProcessingJob.created_at)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if job is None:
        return None
    job.status = "downloading"
    job.current_stage = "downloading"
    job.attempt_count += 1
    job.started_at = job.started_at or now
    job.last_heartbeat_at = now
    job.lease_owner = worker_id
    job.lease_expires_at = now + timedelta(seconds=settings.processing_worker_lease_seconds)
    session.commit()
    session.refresh(job)
    return job


def heartbeat(session: Session, job_id: UUID, worker_id: str, *, progress: int, stage: str) -> ProcessingJob:
    job = session.scalar(
        select(ProcessingJob).where(ProcessingJob.id == job_id, ProcessingJob.lease_owner == worker_id).with_for_update()
    )
    if job is None or job.status in TERMINAL_STATUSES:
        raise ValueError("Processing job lease is no longer held by this worker")
    if job.cancellation_requested_at:
        transition_job(job, "cancelled", stage="cancelled")
    else:
        if not 0 <= progress <= 100:
            raise ValueError("Progress must be between 0 and 100")
        if stage != job.status:
            transition_job(job, stage, progress=progress, stage=stage)
        else:
            job.progress_percent = progress
            job.current_stage = stage
    job.last_heartbeat_at = datetime.now(UTC)
    if job.status not in TERMINAL_STATUSES:
        job.lease_expires_at = job.last_heartbeat_at + timedelta(seconds=settings.processing_worker_lease_seconds)
    session.commit()
    session.refresh(job)
    return job
