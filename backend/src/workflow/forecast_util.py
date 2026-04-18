"""Lightweight linear trend on daily counts — no sklearn (baseline ML-style forecast)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, List, Tuple


def linreg(xs: List[float], ys: List[float]) -> Tuple[float, float]:
    n = len(xs)
    if n < 2:
        return float(ys[-1] if ys else 0.0), 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den < 1e-12:
        return my, 0.0
    b = sum((xi - mx) * (yi - my) for xi, yi in zip(xs, ys)) / den
    a = my - b * mx
    return a, b


def forecast_series(
    daily: Dict[str, int],
    *,
    horizon_days: int = 7,
) -> Dict[str, object]:
    """
    daily: ISO date string -> count (missing days treated as 0 in range).
    Returns next `horizon_days` point forecasts + bands (simple RMSE heuristic).
    """
    if not daily:
        return {
            "method": "linear_trend_on_daily_run_counts",
            "history_days": 0,
            "forecast": [],
            "note": "No history — collect workflow runs first.",
        }
    keys = sorted(daily.keys())
    start = date.fromisoformat(keys[0])
    end = date.fromisoformat(keys[-1])
    span = (end - start).days + 1
    xs: List[float] = []
    ys: List[float] = []
    for i in range(span):
        d = start + timedelta(days=i)
        ds = d.isoformat()
        xs.append(float(i))
        ys.append(float(daily.get(ds, 0)))
    a, b = linreg(xs, ys)
    preds: List[Dict[str, object]] = []
    resid = [ys[i] - (a + b * xs[i]) for i in range(len(xs))]
    rmse = (sum(r * r for r in resid) / max(1, len(resid))) ** 0.5
    for h in range(1, horizon_days + 1):
        x = float(span - 1 + h)
        yhat = max(0.0, a + b * x)
        preds.append(
            {
                "date": (end + timedelta(days=h)).isoformat(),
                "expected_runs": round(yhat, 2),
                "low": round(max(0.0, yhat - 1.28 * rmse), 2),
                "high": round(yhat + 1.28 * rmse, 2),
            }
        )
    return {
        "method": "linear_trend_on_daily_run_counts",
        "history_days": span,
        "coefficients": {"intercept": round(a, 4), "slope_per_day": round(b, 4)},
        "rmse_baseline": round(rmse, 4),
        "forecast": preds,
        "disclaimer": "Univariate baseline; use for alerting thresholds, not capacity guarantees.",
    }
