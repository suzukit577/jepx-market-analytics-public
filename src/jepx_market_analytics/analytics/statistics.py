"""Calculate descriptive statistics shared across market analyses."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


def pearson_autocorrelation(values: NDArray[np.float64], lag: int) -> float:
    """Return Pearson autocorrelation at the requested lag for a finite one-dimensional series."""
    if values.ndim != 1 or not np.isfinite(values).all():
        raise ValueError("Autocorrelation requires a finite one-dimensional series.")
    if lag <= 0 or lag >= len(values):
        raise ValueError("Autocorrelation lag must lie inside the observed series.")
    left = values[lag:]
    right = values[:-lag]
    if np.std(left) == 0.0 or np.std(right) == 0.0:
        raise ValueError("Autocorrelation is undefined for a constant series.")
    return float(np.corrcoef(left, right)[0, 1])
