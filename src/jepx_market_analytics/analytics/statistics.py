"""複数の市場分析で共有する基本統計量を計算する"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray


def pearson_autocorrelation(values: NDArray[np.float64], lag: int) -> float:
    """有限な1次元系列について、指定lagのPearson自己相関を返す"""
    if values.ndim != 1 or not np.isfinite(values).all():
        raise ValueError("Autocorrelation requires a finite one-dimensional series.")
    if lag <= 0 or lag >= len(values):
        raise ValueError("Autocorrelation lag must lie inside the observed series.")
    left = values[lag:]
    right = values[:-lag]
    if np.std(left) == 0.0 or np.std(right) == 0.0:
        raise ValueError("Autocorrelation is undefined for a constant series.")
    return float(np.corrcoef(left, right)[0, 1])
