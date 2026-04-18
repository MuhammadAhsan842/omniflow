"""Empirical Bayes (Beta–Binomial) accuracy and autonomy τ from live outcomes."""

from __future__ import annotations

from typing import Tuple

from scipy.stats import beta as beta_dist


def posterior_accuracy_and_tau(
    successes: int,
    failures: int,
    *,
    prior_alpha: float = 8.0,
    prior_beta: float = 2.0,
    base_tau: float = 0.06,
) -> Tuple[float, float, float, float]:
    """
    Posterior mean accuracy A = (α+k)/(α+β+n).
    τ scales with uncertainty: wider Beta posterior → slightly looser τ.
    """
    a = prior_alpha + successes
    b = prior_beta + failures
    n = successes + failures
    if n == 0:
        mean_acc = prior_alpha / (prior_alpha + prior_beta)
        # informative prior → moderate τ
        tau = max(0.008, base_tau * (0.92 / max(mean_acc, 0.5)))
        return mean_acc, tau, a, b

    mean_acc = a / (a + b)
    # 95% credible interval width shrinks with data — use as risk dial
    lo, hi = beta_dist.interval(0.95, a, b)
    width = max(hi - lo, 0.02)
    tau = max(0.005, base_tau * width * (0.95 / max(mean_acc, 0.55)))
    return float(mean_acc), float(tau), float(a), float(b)
