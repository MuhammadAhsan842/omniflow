"""Talent module business logic."""

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.modules.talent.models import Job, Candidate, Interview, Employee

logger = logging.getLogger(__name__)

_EMPTY_TALENT_METRICS = {
    "total_jobs": 0,
    "open_jobs": 0,
    "total_candidates": 0,
    "screening_pass_rate": 0.0,
    "avg_screening_score": 0.0,
}
from src.events.producer import publish_event, EventType


class TalentService:
    """Talent management business logic."""

    @staticmethod
    async def create_job(
        tenant_id: str,
        title: str,
        description: str,
        department: str,
        location: str,
        posted_by: str,
        requirements: list,
        db: AsyncSession
    ) -> Job:
        """Create a new job posting."""
        job = Job(
            tenant_id=tenant_id,
            title=title,
            description=description,
            department=department,
            location=location,
            posted_by=posted_by,
            requirements=requirements,
            status="draft"
        )
        db.add(job)
        await db.flush()

        await publish_event(
            event_type=EventType.AGENT_DECISION,
            tenant_id=tenant_id,
            user_id=posted_by,
            data={"action": "job_created", "job_id": job.id, "title": title}
        )

        return job

    @staticmethod
    async def list_jobs(tenant_id: str, db: AsyncSession) -> list[Job]:
        """List all jobs for tenant."""
        stmt = select(Job).where(Job.tenant_id == tenant_id).order_by(Job.created_at.desc())
        result = await db.execute(stmt)
        return result.scalars().all()

    @staticmethod
    async def create_candidate(
        tenant_id: str,
        first_name: str,
        last_name: str,
        email: str,
        job_id: str,
        skills: list,
        experience_years: int,
        db: AsyncSession
    ) -> Candidate:
        """Create a new candidate."""
        candidate = Candidate(
            tenant_id=tenant_id,
            first_name=first_name,
            last_name=last_name,
            email=email,
            job_id=job_id,
            skills=skills,
            experience_years=experience_years,
            status="new"
        )
        db.add(candidate)
        await db.flush()

        await publish_event(
            event_type=EventType.AGENT_DECISION,
            tenant_id=tenant_id,
            data={"action": "candidate_created", "candidate_id": candidate.id, "email": email}
        )

        return candidate

    @staticmethod
    async def screen_candidate(
        candidate_id: str,
        score: float,
        db: AsyncSession
    ) -> Candidate:
        """Screen candidate (AI agent action)."""
        candidate = await db.get(Candidate, candidate_id)
        candidate.screening_score = score
        candidate.status = "screening" if score >= 0.7 else "rejected"
        await db.flush()

        await publish_event(
            event_type=EventType.AGENT_DECISION,
            tenant_id=candidate.tenant_id,
            data={
                "action": "candidate_screened",
                "candidate_id": candidate_id,
                "score": score,
                "passed": candidate.status == "screening"
            }
        )

        return candidate

    @staticmethod
    async def list_candidates(tenant_id: str, db: AsyncSession) -> list[Candidate]:
        """List all candidates for tenant."""
        stmt = select(Candidate).where(Candidate.tenant_id == tenant_id).order_by(Candidate.created_at.desc())
        result = await db.execute(stmt)
        return result.scalars().all()

    @staticmethod
    async def get_candidate_metrics(tenant_id: str, db: AsyncSession) -> dict:
        """Get talent metrics."""
        try:
            jobs = await TalentService.list_jobs(tenant_id, db)
            candidates = await TalentService.list_candidates(tenant_id, db)
        except Exception as e:
            logger.warning("get_candidate_metrics degraded (missing tables or DB error): %s", e)
            return dict(_EMPTY_TALENT_METRICS)

        return {
            "total_jobs": len(jobs),
            "open_jobs": len([j for j in jobs if j.status == "open"]),
            "total_candidates": len(candidates),
            "screening_pass_rate": sum(1 for c in candidates if c.screening_score and c.screening_score >= 0.7) / max(len([c for c in candidates if c.screening_score]), 1),
            "avg_screening_score": sum(c.screening_score or 0 for c in candidates) / max(len(candidates), 1)
        }
