"""Interval helpers used across the merge. Wilson score intervals for one proportion; stratified estimates of a
count (sum over strata of N_h * p_h) with a normal interval using the finite-population correction, and the
Wilson bounds per stratum summed as a conservative alternative."""
from math import sqrt

Z = 1.96


def wilson(k, n, z=Z):
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def stratified(strata, z=Z):
    """strata: list of (N_h, k_h, n_h). Returns (estimate, lo, hi, lo_wilson_sum, hi_wilson_sum)."""
    est = var = lo_w = hi_w = 0.0
    for N, k, n in strata:
        p = k / n if n else 0.0
        est += N * p
        fpc = (N - n) / (N - 1) if N > 1 else 0.0
        var += (N ** 2) * p * (1 - p) / max(n - 1, 1) * fpc
        a, b = wilson(k, n, z)
        lo_w += N * a
        hi_w += N * b
    se = sqrt(var)
    return est, max(0.0, est - z * se), est + z * se, lo_w, hi_w


def fmt_pct(k, n):
    a, b = wilson(k, n)
    return f"{k}/{n} = {100*k/n:.0f}% (95% CI {100*a:.0f}–{100*b:.0f}%)"
