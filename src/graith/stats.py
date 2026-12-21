"""Mean and 95% Student-t interval over episodes, without SciPy."""

from __future__ import annotations

import math
import statistics


def _betacf(a: float, b: float, x: float) -> float:
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        for aa in (m * (b - m) * x / ((qam + m2) * (a + m2)),
                   -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))):
            d = 1.0 + aa * d
            d = 1.0 / (d if abs(d) > tiny else tiny)
            c = 1.0 + aa / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1.0) < 3e-16:
            break
    return h


def _betai(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1.0 - x) / b


def t_crit95(df: int) -> float:
    """Two-sided 95% critical value of Student's t with ``df`` degrees of freedom."""
    lo, hi = 0.0, 1000.0
    for _ in range(200):
        mid = (lo + hi) / 2
        p = _betai(df / 2.0, 0.5, df / (df + mid * mid))  # two-sided tail
        lo, hi = (mid, hi) if p > 0.05 else (lo, mid)
    return (lo + hi) / 2


def summarize(values: list[float]) -> dict[str, float | int]:
    """``mean``, ``ci95`` (Student-t half-width), ``n``, ``min``, ``max``."""
    vals = [float(v) for v in values]
    n = len(vals)
    if n == 0:
        raise ValueError("no values")
    mean = statistics.fmean(vals)
    ci = 0.0 if n < 2 else t_crit95(n - 1) * statistics.stdev(vals) / math.sqrt(n)
    return {"mean": round(mean, 6), "ci95": round(ci, 6), "n": n,
            "min": round(min(vals), 6), "max": round(max(vals), 6)}


def fmt(summary: dict, digits: int = 1) -> str:
    """``"66.0 ± 5.1"``."""
    return f"{summary['mean']:.{digits}f} ± {summary['ci95']:.{digits}f}"
