"""PureLens HTTP API."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.db.session import get_db
from src.modules.purelens.service import PureLensService

router = APIRouter()


class VerdictCreate(BaseModel):
    tier: str = Field(..., min_length=1)
    thread_id: Optional[str] = None
    interrupt_id: Optional[str] = None
    dossier_summary: Optional[str] = None


@router.get("/suppliers")
async def list_suppliers(
    current_user: User = Depends(require_user("purelens:suppliers:view")),
    db: AsyncSession = Depends(get_db),
):
    rows = await PureLensService.list_suppliers(current_user.tenant_id, db)
    return [
        {
            "id": s.id,
            "name": s.name,
            "region": s.region,
            "licence_status": s.licence_status,
            "prior_violations": s.prior_violations,
            "doc_completeness": s.doc_completeness,
            "notes": s.notes,
        }
        for s in rows
    ]


@router.get("/samples")
async def list_samples(
    current_user: User = Depends(require_user("purelens:samples:view")),
    db: AsyncSession = Depends(get_db),
):
    rows = await PureLensService.list_samples(current_user.tenant_id, db)
    return [
        {
            "id": s.id,
            "sample_code": s.sample_code,
            "supplier_id": s.supplier_id,
            "region": s.region,
            "gps": s.gps,
            "collected_at": s.collected_at,
            "notes": s.notes,
            "status": s.status,
            "preliminary_tier": s.preliminary_tier,
            "demo_key": s.demo_key,
            "has_photo": bool(s.photo_data_url),
        }
        for s in rows
    ]


@router.get("/samples/{sample_id}")
async def get_sample(
    sample_id: str,
    current_user: User = Depends(require_user("purelens:samples:view")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    sample = await PureLensService.get_sample(current_user.tenant_id, sample_id, db)
    if not sample:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Sample not found")
    supplier = None
    if sample.supplier_id:
        supplier = await PureLensService.get_supplier(current_user.tenant_id, sample.supplier_id, db)
    complaints = await PureLensService.list_complaints(
        current_user.tenant_id, db, supplier_id=sample.supplier_id
    )
    verdicts = await PureLensService.list_verdicts(
        current_user.tenant_id, db, sample_id=sample.id
    )
    goal = PureLensService.build_inspection_goal(sample, supplier, complaints)
    return {
        "id": sample.id,
        "sample_code": sample.sample_code,
        "supplier_id": sample.supplier_id,
        "supplier": (
            {
                "id": supplier.id,
                "name": supplier.name,
                "region": supplier.region,
                "licence_status": supplier.licence_status,
                "prior_violations": supplier.prior_violations,
                "doc_completeness": supplier.doc_completeness,
            }
            if supplier
            else None
        ),
        "region": sample.region,
        "gps": sample.gps,
        "collected_at": sample.collected_at,
        "notes": sample.notes,
        "status": sample.status,
        "preliminary_tier": sample.preliminary_tier,
        "seed_signals": sample.seed_signals,
        "demo_key": sample.demo_key,
        "photo_data_url": sample.photo_data_url,
        "complaints": [
            {
                "id": c.id,
                "summary": c.summary,
                "channel": c.channel,
                "reported_at": c.reported_at,
                "region": c.region,
            }
            for c in complaints
        ],
        "verdicts": [
            {
                "id": v.id,
                "tier": v.tier,
                "thread_id": v.thread_id,
                "interrupt_id": v.interrupt_id,
                "dossier_summary": v.dossier_summary,
                "created_at": v.created_at.isoformat() if v.created_at else None,
            }
            for v in verdicts
        ],
        "inspection_goal": goal,
    }


@router.get("/complaints")
async def list_complaints(
    current_user: User = Depends(require_user("purelens:complaints:view")),
    db: AsyncSession = Depends(get_db),
):
    rows = await PureLensService.list_complaints(current_user.tenant_id, db)
    return [
        {
            "id": c.id,
            "supplier_id": c.supplier_id,
            "region": c.region,
            "channel": c.channel,
            "summary": c.summary,
            "reported_at": c.reported_at,
        }
        for c in rows
    ]


@router.get("/alerts")
async def list_alerts(
    current_user: User = Depends(require_user("purelens:samples:view")),
    db: AsyncSession = Depends(get_db),
):
    rows = await PureLensService.list_samples(current_user.tenant_id, db)
    return [
        {
            "id": s.id,
            "sample_code": s.sample_code,
            "preliminary_tier": s.preliminary_tier,
            "status": s.status,
            "region": s.region,
            "demo_key": s.demo_key,
        }
        for s in rows
        if (s.preliminary_tier or "").upper() in ("HIGH", "CRITICAL")
    ]


@router.post("/samples/{sample_id}/verdicts")
async def create_verdict(
    sample_id: str,
    body: VerdictCreate,
    current_user: User = Depends(require_user("purelens:samples:view")),
    db: AsyncSession = Depends(get_db),
):
    sample = await PureLensService.get_sample(current_user.tenant_id, sample_id, db)
    if not sample:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Sample not found")
    v = await PureLensService.save_verdict(
        tenant_id=current_user.tenant_id,
        sample_id=sample_id,
        tier=body.tier,
        thread_id=body.thread_id,
        interrupt_id=body.interrupt_id,
        dossier_summary=body.dossier_summary,
        db=db,
    )
    sample.status = "review" if body.tier.upper() in ("HIGH", "CRITICAL") else "closed"
    await db.commit()
    return {"id": v.id, "tier": v.tier, "sample_id": sample_id}
