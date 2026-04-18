"""Feature store ingest, sklearn train, predict — tenant-scoped."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.deps import require_user
from src.auth.models import User
from src.db.session import get_db
from src.analytics.ml_engine import ingest_feature_rows, predict_with_model, train_and_store_model

router = APIRouter(prefix="/ml", tags=["AnalyticsML"])


class FeatureIngestRow(BaseModel):
    entity_key: str = Field(..., min_length=1, max_length=256)
    features: Dict[str, Any] = Field(default_factory=dict)
    label_binary: Optional[int] = Field(None, ge=0, le=1)
    label_float: Optional[float] = None


class FeatureIngestBody(BaseModel):
    rows: List[FeatureIngestRow] = Field(..., min_length=1, max_length=5000)


class TrainBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=128)
    task: str = Field(..., pattern=r"^(binary|regression)$")
    feature_keys: Optional[List[str]] = None


class PredictBody(BaseModel):
    model_name: str = Field(..., min_length=1, max_length=128)
    features: Dict[str, Any] = Field(default_factory=dict)


@router.post("/features/ingest")
async def ml_features_ingest(
    body: FeatureIngestBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    n = await ingest_feature_rows(
        db,
        tenant_id=str(current_user.tenant_id),
        rows=[r.model_dump() for r in body.rows],
    )
    await db.commit()
    return {"ingested": n}


@router.post("/models/train")
async def ml_train(
    body: TrainBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        out = await train_and_store_model(
            db,
            tenant_id=str(current_user.tenant_id),
            name=body.name,
            task=body.task,
            feature_keys=body.feature_keys,
        )
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    await db.commit()
    return out


@router.post("/models/predict")
async def ml_predict(
    body: PredictBody,
    current_user: User = Depends(require_user("workflow:trigger:create")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    try:
        out = await predict_with_model(
            db,
            tenant_id=str(current_user.tenant_id),
            name=body.model_name,
            features=body.features,
        )
    except LookupError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Model not found") from None
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    return out
