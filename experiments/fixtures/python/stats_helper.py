"""Bounded engineering correction fixture (intentional bug for benchmark Task T_PY_CORRECTION)."""


def weighted_mean(values: list[float], weights: list[float]) -> float:
    """Return weighted mean of values using weights."""
    total = sum(v * w for v, w in zip(values, weights))
    return total / len(values)
