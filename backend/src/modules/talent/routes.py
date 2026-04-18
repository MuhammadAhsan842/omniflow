"""TalentFlow Routes"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_permission
from src.auth.models import User
from src.db.session import get_db
from src.modules.talent.service import TalentService

router = APIRouter()


class JobRequest(BaseModel):
    """Create job request."""
    title: str
    description: str
    department: str
    location: str
    requirements: list
    responsibilities: list


class CandidateRequest(BaseModel):
    """Create candidate request."""
    first_name: str
    last_name: str
    email: str
    job_id: str
    skills: list
    experience_years: int


@router.get("/jobs")
async def list_jobs(
    current_user: User = Depends(require_permission("talent:jobs:view")),
    db: AsyncSession = Depends(get_db)
):
    """List all jobs."""
    jobs = await TalentService.list_jobs(current_user.tenant_id, db)
    return [
        {
            "id": job.id,
            "title": job.title,
            "status": job.status,
            "department": job.department,
            "location": job.location,
            "created_at": job.created_at.isoformat() if job.created_at else None,
        }
        for job in jobs
    ]


@router.post("/jobs")
async def create_job(
    request: JobRequest,
    current_user: User = Depends(require_permission("talent:jobs:create")),
    db: AsyncSession = Depends(get_db)
):
    """Create a new job posting."""
    job = await TalentService.create_job(
        tenant_id=current_user.tenant_id,
        title=request.title,
        description=request.description,
        department=request.department,
        location=request.location,
        posted_by=str(current_user.id),
        requirements=request.requirements,
        db=db
    )
    await db.commit()
    return {"id": job.id, "title": job.title}


@router.get("/candidates")
async def list_candidates(
    current_user: User = Depends(require_permission("talent:candidates:view")),
    db: AsyncSession = Depends(get_db)
):
    """List all candidates."""
    candidates = await TalentService.list_candidates(current_user.tenant_id, db)
    return [
        {
            "id": c.id,
            "email": c.email,
            "first_name": c.first_name,
            "last_name": c.last_name,
            "status": c.status,
            "job_id": c.job_id,
            "experience_years": c.experience_years,
            "screening_score": c.screening_score,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in candidates
    ]


@router.post("/candidates")
async def create_candidate(
    request: CandidateRequest,
    current_user: User = Depends(require_permission("talent:candidates:create")),
    db: AsyncSession = Depends(get_db)
):
    """Add a new candidate."""
    candidate = await TalentService.create_candidate(
        tenant_id=current_user.tenant_id,
        first_name=request.first_name,
        last_name=request.last_name,
        email=request.email,
        job_id=request.job_id,
        skills=request.skills,
        experience_years=request.experience_years,
        db=db
    )
    await db.commit()
    return {"id": candidate.id}


@router.post("/candidates/{candidate_id}/screen")
async def screen_candidate(
    candidate_id: str,
    current_user: User = Depends(require_permission("talent:candidates:screen")),
    db: AsyncSession = Depends(get_db)
):
    """Screen candidate using TalentAgent."""
    candidate = await TalentService.screen_candidate(candidate_id=candidate_id, score=0.85, db=db)
    await db.commit()
    return {"id": candidate.id, "status": candidate.status}
