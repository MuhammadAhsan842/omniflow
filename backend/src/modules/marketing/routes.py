"""MarketFlow / Marketing routes — campaigns, audiences, performance metrics."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.db.session import get_db
from src.modules.marketing.service import MarketingService

router = APIRouter()

_TYPES = {"email", "social", "ppc", "content", "event", "webinar"}
_STATUSES = {"draft", "scheduled", "active", "paused", "completed", "cancelled"}


class CampaignRequest(BaseModel):
    """Create-campaign payload."""

    name: str
    campaign_type: str
    budget: float = Field(ge=0)
    channels: list[str] = []
    description: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None


class StatusUpdateRequest(BaseModel):
    """Change a campaign's lifecycle status."""

    status: str


@router.get("/campaigns")
async def list_campaigns(
    current_user: User = Depends(require_user("marketing:campaigns:view")),
    db: AsyncSession = Depends(get_db),
):
    """List campaigns with their rolled-up performance metrics."""
    return await MarketingService.list_campaign_performance(current_user.tenant_id, db)


@router.post("/campaigns")
async def create_campaign(
    request: CampaignRequest,
    current_user: User = Depends(require_user("marketing:campaigns:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Create a new marketing campaign."""
    if request.campaign_type not in _TYPES:
        raise HTTPException(status_code=422, detail=f"Invalid campaign_type '{request.campaign_type}'")
    campaign = await MarketingService.create_campaign(
        tenant_id=current_user.tenant_id,
        name=request.name,
        campaign_type=request.campaign_type,
        budget=request.budget,
        channels=request.channels,
        description=request.description,
        start_date=request.start_date,
        end_date=request.end_date,
        created_by=str(current_user.id),
        db=db,
    )
    await db.commit()
    return {"id": campaign.id, "name": campaign.name, "status": campaign.status}


@router.patch("/campaigns/{campaign_id}/status")
async def update_campaign_status(
    campaign_id: str,
    request: StatusUpdateRequest,
    current_user: User = Depends(require_user("marketing:campaigns:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Move a campaign to a new lifecycle status."""
    if request.status not in _STATUSES:
        raise HTTPException(status_code=422, detail=f"Invalid status '{request.status}'")
    try:
        campaign = await MarketingService.update_status(
            campaign_id, request.status, str(current_user.id), db
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await db.commit()
    return {"id": campaign.id, "status": campaign.status}


@router.get("/metrics")
async def get_marketing_metrics(
    current_user: User = Depends(require_user("marketing:analytics:view")),
    db: AsyncSession = Depends(get_db),
):
    """Tenant-wide marketing aggregate — spend, impressions, CTR, ROI."""
    return await MarketingService.get_marketing_metrics(current_user.tenant_id, db)


@router.get("/audiences")
async def list_audiences(
    current_user: User = Depends(require_user("marketing:campaigns:view")),
    db: AsyncSession = Depends(get_db),
):
    """List audience segments."""
    audiences = await MarketingService.list_audiences(current_user.tenant_id, db)
    return [
        {
            "id": a.id,
            "name": a.name,
            "description": a.description,
            "size": int(a.size or 0),
            "tags": a.tags or [],
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in audiences
    ]


@router.get("/emails")
async def list_emails(
    current_user: User = Depends(require_user("marketing:campaigns:view")),
    db: AsyncSession = Depends(get_db),
):
    """List marketing email templates with engagement counters."""
    emails = await MarketingService.list_emails(current_user.tenant_id, db)
    return [
        {
            "id": e.id,
            "campaign_id": e.campaign_id,
            "subject": e.subject,
            "sent_count": int(e.sent_count or 0),
            "open_count": int(e.open_count or 0),
            "click_count": int(e.click_count or 0),
            "unsubscribe_count": int(e.unsubscribe_count or 0),
            "open_rate": round((int(e.open_count or 0) / int(e.sent_count or 1)) * 100, 1),
        }
        for e in emails
    ]
