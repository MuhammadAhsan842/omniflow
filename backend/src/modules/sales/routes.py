"""GrowthFlow / Sales routes — opportunities, deals, pipeline metrics."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.db.session import get_db
from src.modules.sales.service import SalesService

router = APIRouter()

_STAGES = {"lead", "qualified", "proposal", "negotiation", "won", "lost"}


class OpportunityRequest(BaseModel):
    """Create-opportunity payload."""

    name: str
    company_name: str
    contact_email: str
    amount: float = Field(ge=0)
    stage: str = "lead"
    probability: float = Field(default=20.0, ge=0, le=100)
    source: str = "inbound"
    description: Optional[str] = None
    expected_close_date: Optional[datetime] = None


class StageUpdateRequest(BaseModel):
    """Move an opportunity to a new stage."""

    stage: str


def _opportunity_dict(o) -> dict:
    return {
        "id": o.id,
        "name": o.name,
        "description": o.description,
        "company_name": o.company_name,
        "contact_email": o.contact_email,
        "stage": o.stage,
        "severity": o.severity,
        "amount": float(o.amount or 0.0),
        "currency": o.currency,
        "probability": float(o.probability or 0.0),
        "source": o.source,
        "expected_close_date": o.expected_close_date.isoformat() if o.expected_close_date else None,
        "created_at": o.created_at.isoformat() if o.created_at else None,
    }


@router.get("/opportunities")
async def list_opportunities(
    current_user: User = Depends(require_user("sales:opportunities:view")),
    db: AsyncSession = Depends(get_db),
):
    """List every sales opportunity for the tenant."""
    opps = await SalesService.list_opportunities(current_user.tenant_id, db)
    return [_opportunity_dict(o) for o in opps]


@router.post("/opportunities")
async def create_opportunity(
    request: OpportunityRequest,
    current_user: User = Depends(require_user("sales:opportunities:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Create a new opportunity in the pipeline."""
    if request.stage not in _STAGES:
        raise HTTPException(status_code=422, detail=f"Invalid stage '{request.stage}'")
    opp = await SalesService.create_opportunity(
        tenant_id=current_user.tenant_id,
        name=request.name,
        company_name=request.company_name,
        contact_email=request.contact_email,
        amount=request.amount,
        stage=request.stage,
        probability=request.probability,
        source=request.source,
        description=request.description,
        expected_close_date=request.expected_close_date,
        created_by=str(current_user.id),
        db=db,
    )
    await db.commit()
    return _opportunity_dict(opp)


@router.patch("/opportunities/{opportunity_id}/stage")
async def update_opportunity_stage(
    opportunity_id: str,
    request: StageUpdateRequest,
    current_user: User = Depends(require_user("sales:opportunities:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Move an opportunity to a new stage. Reaching `won` records a Deal."""
    if request.stage not in _STAGES:
        raise HTTPException(status_code=422, detail=f"Invalid stage '{request.stage}'")
    try:
        opp, deal = await SalesService.update_stage(
            opportunity_id, request.stage, str(current_user.id), db
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    await db.commit()
    return {"opportunity": _opportunity_dict(opp), "deal_id": deal.id if deal else None}


@router.get("/deals")
async def list_deals(
    current_user: User = Depends(require_user("sales:opportunities:view")),
    db: AsyncSession = Depends(get_db),
):
    """List closed-won deals for the tenant."""
    deals = await SalesService.list_deals(current_user.tenant_id, db)
    return [
        {
            "id": d.id,
            "opportunity_id": d.opportunity_id,
            "deal_name": d.deal_name,
            "company_name": d.company_name,
            "amount": float(d.amount or 0.0),
            "currency": d.currency,
            "closed_date": d.closed_date.isoformat() if d.closed_date else None,
        }
        for d in deals
    ]


@router.get("/metrics")
async def get_sales_metrics(
    current_user: User = Depends(require_user("sales:pipeline:view")),
    db: AsyncSession = Depends(get_db),
):
    """Pipeline health metrics — open value, weighted value, win rate."""
    return await SalesService.get_pipeline_metrics(current_user.tenant_id, db)


@router.get("/pipeline")
async def get_pipeline(
    current_user: User = Depends(require_user("sales:pipeline:view")),
    db: AsyncSession = Depends(get_db),
):
    """Stage-by-stage funnel view of the open pipeline."""
    metrics = await SalesService.get_pipeline_metrics(current_user.tenant_id, db)
    breakdown = metrics["stage_breakdown"]
    order = ["lead", "qualified", "proposal", "negotiation", "won", "lost"]
    return {
        "stages": [{"stage": s, "count": breakdown.get(s, 0)} for s in order],
        "open_opportunities": metrics["open_opportunities"],
        "weighted_pipeline_value": metrics["weighted_pipeline_value"],
    }


@router.post("/sync-to-twenty")
async def sync_to_twenty(
    current_user: User = Depends(require_user("sales:opportunities:manage")),
    db: AsyncSession = Depends(get_db),
):
    """Push the provider-contracting pipeline into Twenty CRM as company records."""
    return await SalesService.sync_to_twenty(current_user.tenant_id, db)
