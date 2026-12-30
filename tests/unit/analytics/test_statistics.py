"""Test boundary conditions of shared market statistics."""

import numpy as np
import pytest

from jepx_market_analytics.analytics.statistics import pearson_autocorrelation


def test_pearson_autocorrelation_uses_only_overlapping_values() -> None:
    values = np.asarray([1.0, 3.0, 2.0, 5.0, 4.0], dtype=np.float64)

    actual = pearson_autocorrelation(values, 2)

    expected = float(np.corrcoef(values[2:], values[:-2])[0, 1])
    assert actual == pytest.approx(expected)


@pytest.mark.parametrize("lag", [0, 4])
def test_pearson_autocorrelation_rejects_invalid_lag(lag: int) -> None:
    values = np.asarray([1.0, 2.0, 3.0, 4.0], dtype=np.float64)

    with pytest.raises(ValueError, match="lag"):
        pearson_autocorrelation(values, lag)


def test_pearson_autocorrelation_rejects_constant_series() -> None:
    values = np.ones(5, dtype=np.float64)

    with pytest.raises(ValueError, match="constant"):
        pearson_autocorrelation(values, 1)
