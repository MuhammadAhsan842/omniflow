"""Sklearn training + inference over OmniMLFeatureObservation (feature store)."""

from __future__ import annotations

import asyncio
import base64
import logging
import pickle
import uuid
from typing import Any, Dict, List, Optional, Sequence, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.workflow.omni_models import OmniMLFeatureObservation, OmniMLTrainedModel

logger = logging.getLogger(__name__)


def _sklearn_modules():
    try:
        import numpy as np
        from sklearn.linear_model import LogisticRegression, Ridge
        from sklearn.metrics import accuracy_score, mean_squared_error

        return np, LogisticRegression, Ridge, accuracy_score, mean_squared_error
    except ImportError as e:
        raise RuntimeError(
            "scikit-learn and numpy are required for ML routes. Install with: pip install scikit-learn pandas"
        ) from e


def _vectorize(features: Dict[str, Any], keys: Sequence[str]) -> List[float]:
    row: List[float] = []
    for k in keys:
        v = features.get(k, 0)
        try:
            row.append(float(v))
        except (TypeError, ValueError):
            row.append(0.0)
    return row


def _discover_keys(rows: List[OmniMLFeatureObservation]) -> List[str]:
    keys: set[str] = set()
    for r in rows:
        if isinstance(r.features_json, dict):
            keys.update(r.features_json.keys())
    return sorted(keys)


def _train_sync(
    X: List[List[float]],
    y: List[float],
    task: str,
) -> Tuple[Any, Dict[str, Any]]:
    np, LogisticRegression, Ridge, accuracy_score, mean_squared_error = _sklearn_modules()
    arr_x = np.array(X, dtype=float)
    arr_y = np.array(y, dtype=float)
    metrics: Dict[str, Any] = {}
    if task == "binary":
        clf = LogisticRegression(max_iter=2000, class_weight="balanced")
        clf.fit(arr_x, arr_y.astype(int))
        pred = clf.predict(arr_x)
        metrics["train_accuracy"] = float(accuracy_score(arr_y.astype(int), pred))
        return clf, metrics
    if task == "regression":
        reg = Ridge(alpha=1.0)
        reg.fit(arr_x, arr_y)
        pred = reg.predict(arr_x)
        metrics["train_mse"] = float(mean_squared_error(arr_y, pred))
        return reg, metrics
    raise ValueError("task must be binary or regression")


async def ingest_feature_rows(
    session: AsyncSession,
    *,
    tenant_id: str,
    rows: List[Dict[str, Any]],
) -> int:
    n = 0
    for item in rows:
        obs = OmniMLFeatureObservation(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            entity_key=str(item["entity_key"])[:256],
            features_json=dict(item["features"]),
            label_binary=item.get("label_binary"),
            label_float=item.get("label_float"),
        )
        session.add(obs)
        n += 1
    await session.flush()
    return n


async def train_and_store_model(
    session: AsyncSession,
    *,
    tenant_id: str,
    name: str,
    task: str,
    feature_keys: Optional[List[str]] = None,
) -> Dict[str, Any]:
    stmt = select(OmniMLFeatureObservation).where(OmniMLFeatureObservation.tenant_id == tenant_id)
    res = await session.execute(stmt)
    all_rows = list(res.scalars().all())
    if task == "binary":
        labeled = [r for r in all_rows if r.label_binary is not None]
    else:
        labeled = [r for r in all_rows if r.label_float is not None]
    if len(labeled) < 2:
        raise ValueError("Need at least 2 labeled observations for training")
    keys = feature_keys if feature_keys else _discover_keys(labeled)
    if not keys:
        raise ValueError("No feature keys found")
    X: List[List[float]] = []
    y: List[float] = []
    for r in labeled:
        if not isinstance(r.features_json, dict):
            continue
        X.append(_vectorize(r.features_json, keys))
        if task == "binary":
            y.append(float(r.label_binary or 0))
        else:
            y.append(float(r.label_float or 0.0))
    model, metrics = await asyncio.to_thread(_train_sync, X, y, task)
    blob = base64.b64encode(pickle.dumps(model, protocol=pickle.HIGHEST_PROTOCOL)).decode("ascii")
    stmt_m = select(OmniMLTrainedModel).where(
        OmniMLTrainedModel.tenant_id == tenant_id,
        OmniMLTrainedModel.name == name,
    )
    existing = (await session.execute(stmt_m)).scalar_one_or_none()
    if existing:
        existing.task = task
        existing.feature_keys_json = list(keys)
        existing.sklearn_pickled_b64 = blob
        existing.metrics_json = metrics
        mid = existing.id
    else:
        row = OmniMLTrainedModel(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            name=name,
            task=task,
            feature_keys_json=list(keys),
            sklearn_pickled_b64=blob,
            metrics_json=metrics,
        )
        session.add(row)
        mid = row.id
    await session.flush()
    return {"model_id": mid, "name": name, "task": task, "feature_keys": keys, "n_samples": len(y), "metrics": metrics}


async def predict_with_model(
    session: AsyncSession,
    *,
    tenant_id: str,
    name: str,
    features: Dict[str, Any],
) -> Dict[str, Any]:
    stmt = select(OmniMLTrainedModel).where(
        OmniMLTrainedModel.tenant_id == tenant_id,
        OmniMLTrainedModel.name == name,
    )
    row = (await session.execute(stmt)).scalar_one_or_none()
    if not row:
        raise LookupError("model_not_found")
    keys = list(row.feature_keys_json or [])
    if not keys:
        raise ValueError("model has no feature_keys")
    model = pickle.loads(base64.b64decode(row.sklearn_pickled_b64.encode("ascii")))
    vec = _vectorize(features, keys)
    np, _, _, _, _ = _sklearn_modules()
    arr = np.array([vec], dtype=float)
    if row.task == "binary":
        pred = int(model.predict(arr)[0])
        proba = None
        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(arr)[0].tolist()
        return {"task": "binary", "prediction": pred, "proba": proba}
    val = float(model.predict(arr)[0])
    return {"task": "regression", "prediction": val}
