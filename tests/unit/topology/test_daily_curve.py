"""Test daily cubical PH, normalization and diagram distances."""

from datetime import date

import numpy as np

from jepx_market_analytics.topology.daily_curve import daily_curve_topology, normalize_curve
from jepx_market_analytics.topology.distance import bottleneck_distance, find_similar_days


def test_single_and_double_peak_curves_have_expected_components() -> None:
    """Expect one and two persistent peak points on synthetic single- and double-peak curves."""
    single = daily_curve_topology(np.asarray([0.0, 1.0, 3.0, 1.0, 0.0]), "raw")
    double = daily_curve_topology(np.asarray([0.0, 3.0, 0.0, 3.0, 0.0]), "raw")

    assert len(single.peak_diagram) == 1
    assert len(double.peak_diagram) == 2
    np.testing.assert_allclose(single.peak_diagram[0], (-3.0, 0.0))


def test_long_lived_peak_survives_small_noise() -> None:
    """Preserve the main peak lifetime under small price perturbations."""
    curve = np.asarray([0.0, 1.0, 3.0, 1.0, 0.0])
    noisy = curve + np.asarray([0.02, -0.03, 0.04, -0.01, 0.01])

    clean = daily_curve_topology(curve, "raw").peak_diagram
    perturbed = daily_curve_topology(noisy, "raw").peak_diagram

    assert float(np.max(perturbed[:, 1] - perturbed[:, 0])) > 2.9
    assert bottleneck_distance(clean, perturbed) <= 0.05


def test_zscore_removes_affine_price_level() -> None:
    """Remove positive scale and level differences in default shape search preprocessing."""
    curve = np.asarray([1.0, 2.0, 5.0, 2.0, 1.0])

    np.testing.assert_allclose(
        normalize_curve(curve, "zscore"),
        normalize_curve(curve * 4.0 + 10.0, "zscore"),
    )


def test_similar_days_excludes_query_and_orders_distance() -> None:
    """Exclude the query day and sort by increasing combined valley and peak distance."""
    first = date(2026, 1, 1)
    second = date(2026, 1, 2)
    third = date(2026, 1, 3)
    diagrams = {
        first: daily_curve_topology(np.asarray([0.0, 1.0, 3.0, 1.0, 0.0]), "raw"),
        second: daily_curve_topology(np.asarray([0.0, 1.1, 3.1, 1.1, 0.0]), "raw"),
        third: daily_curve_topology(np.asarray([0.0, 3.0, 0.0, 3.0, 0.0]), "raw"),
    }

    result = find_similar_days(first, diagrams, top_k=2)

    assert [row.similar_date for row in result] == [second, third]
    assert result[0].combined_distance <= result[1].combined_distance
