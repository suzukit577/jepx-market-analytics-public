"""Summarize pointwise day-ahead scenario bands as typed artifacts."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike

from jepx_market_analytics.risk.path_processes import PATH_PROCESS_NAMES, ProcessName

_QUANTILE_LEVELS = np.asarray((0.05, 0.25, 0.50, 0.75, 0.95), dtype=np.float64)
type SampleSelectionMethod = Literal["equally_spaced_indices"]
SAMPLE_PATH_COUNT = 500
SAMPLE_PATH_DECIMALS = 3
SAMPLE_SELECTION_METHOD: SampleSelectionMethod = "equally_spaced_indices"


def equally_spaced_path_indices(
    simulations: int,
    sample_count: int = SAMPLE_PATH_COUNT,
) -> tuple[int, ...]:
    """Select evenly spaced path indices by generation order independently of prices."""
    if simulations < 1 or sample_count < 2 or sample_count > simulations:
        raise ValueError("Sample-path count must lie between two and the simulation count.")
    # Use integer arithmetic including both endpoints independently of NumPy rounding.
    return tuple(
        position * (simulations - 1) // (sample_count - 1) for position in range(sample_count)
    )


@dataclass(frozen=True)
class PathSampleSelection:
    """Record the sampling rule and indices fixed before inspecting results."""

    method: SampleSelectionMethod
    sample_count: int
    path_indices: tuple[int, ...]

    def __post_init__(self) -> None:
        """Check that 500 plotted paths have distinct increasing indices."""
        if self.method != SAMPLE_SELECTION_METHOD or self.sample_count != SAMPLE_PATH_COUNT:
            raise ValueError("Path behavior requires the fixed 500-path selection rule.")
        ordered_unique_indices = tuple(sorted(set(self.path_indices)))
        if (
            len(self.path_indices) != self.sample_count
            or ordered_unique_indices != self.path_indices
        ):
            raise ValueError("Sample-path indices must be unique and strictly increasing.")
        if self.path_indices[0] < 0:
            raise ValueError("Sample-path indices must be non-negative.")


@dataclass(frozen=True)
class PathBehaviorSamplePath:
    """Store one fixed sample path of 48 slots for a price process."""

    model: ProcessName
    path_index: int
    prices_yen_per_kwh: tuple[float, ...]

    def __post_init__(self) -> None:
        """Validate path indices and 48 positive finite prices before export."""
        if self.model not in PATH_PROCESS_NAMES or self.path_index < 0:
            raise ValueError("Sample path requires a supported model and non-negative index.")
        if len(self.prices_yen_per_kwh) != 48 or not all(
            np.isfinite(value) and value > 0.0 for value in self.prices_yen_per_kwh
        ):
            raise ValueError("Sample path must contain 48 finite positive prices.")


@dataclass(frozen=True)
class PathBehaviorRow:
    """Store pointwise quantiles and price boundary hit rates for one process and slot."""

    model: ProcessName
    slot: int
    q05_yen_per_kwh: float
    q25_yen_per_kwh: float
    q50_yen_per_kwh: float
    q75_yen_per_kwh: float
    q95_yen_per_kwh: float
    floor_hit_rate: float
    cap_hit_rate: float

    def __post_init__(self) -> None:
        """Check slot range, quantile order and boundary hit rates before export."""
        quantiles = (
            self.q05_yen_per_kwh,
            self.q25_yen_per_kwh,
            self.q50_yen_per_kwh,
            self.q75_yen_per_kwh,
            self.q95_yen_per_kwh,
        )
        if not 1 <= self.slot <= 48:
            raise ValueError("Path-behavior slot must lie between 1 and 48.")
        if not all(np.isfinite(value) for value in quantiles):
            raise ValueError("Path-behavior quantiles must be finite.")
        if any(left > right for left, right in zip(quantiles[:-1], quantiles[1:], strict=True)):
            raise ValueError("Path-behavior quantiles must be non-decreasing.")
        if not 0.0 <= self.floor_hit_rate <= 1.0 or not 0.0 <= self.cap_hit_rate <= 1.0:
            raise ValueError("Path-behavior boundary hit rates must lie between zero and one.")
        if self.floor_hit_rate + self.cap_hit_rate > 1.0:
            raise ValueError("Path-behavior boundary hit rates must not overlap.")


@dataclass(frozen=True)
class PathBehaviorModelSummary:
    """Pass one process's pointwise summaries and fixed sample paths to the pipeline."""

    rows: tuple[PathBehaviorRow, ...]
    sample_paths: tuple[PathBehaviorSamplePath, ...]


@dataclass(frozen=True)
class PathBehaviorSummary:
    """Store pointwise bands and example paths for five methods starting at the same observation."""

    conditioning_date: date
    delivery_date: date
    initial_price_yen_per_kwh: float
    simulations: int
    price_floor_yen_per_kwh: float
    price_cap_yen_per_kwh: float
    model_seeds: dict[ProcessName, int]
    sample_selection: PathSampleSelection
    rows: tuple[PathBehaviorRow, ...]
    sample_paths: tuple[PathBehaviorSamplePath, ...]

    def __post_init__(self) -> None:
        """Require complete comparable artifacts for five methods across 48 slots."""
        if self.delivery_date != self.conditioning_date + timedelta(days=1):
            raise ValueError("Path-behavior delivery date must follow the conditioning date.")
        if self.simulations < 1:
            raise ValueError("Path-behavior simulations must be positive.")
        if (
            not np.isfinite(self.initial_price_yen_per_kwh)
            or not np.isfinite(self.price_floor_yen_per_kwh)
            or not np.isfinite(self.price_cap_yen_per_kwh)
            or self.price_floor_yen_per_kwh <= 0.0
            or self.price_floor_yen_per_kwh >= self.price_cap_yen_per_kwh
            or not self.price_floor_yen_per_kwh
            <= self.initial_price_yen_per_kwh
            <= self.price_cap_yen_per_kwh
        ):
            raise ValueError("Path-behavior prices must be finite and lie inside valid bounds.")
        if set(self.model_seeds) != set(PATH_PROCESS_NAMES) or any(
            seed < 0 for seed in self.model_seeds.values()
        ):
            raise ValueError("Path-behavior seeds must cover the four supported models.")
        expected_keys = {(model, slot) for model in PATH_PROCESS_NAMES for slot in range(1, 49)}
        actual_keys = {(row.model, row.slot) for row in self.rows}
        if len(self.rows) != len(expected_keys) or actual_keys != expected_keys:
            raise ValueError("Path-behavior rows must cover five models and 48 unique slots.")
        if any(
            row.q05_yen_per_kwh < self.price_floor_yen_per_kwh
            or row.q95_yen_per_kwh > self.price_cap_yen_per_kwh
            for row in self.rows
        ):
            raise ValueError("Path-behavior quantiles must lie inside the configured price bounds.")
        expected_indices = equally_spaced_path_indices(
            self.simulations,
            self.sample_selection.sample_count,
        )
        if self.sample_selection.path_indices != expected_indices:
            raise ValueError("Sample-path indices must follow the fixed equally spaced rule.")
        expected_sample_keys = {
            (model, path_index) for model in PATH_PROCESS_NAMES for path_index in expected_indices
        }
        actual_sample_keys = {(path.model, path.path_index) for path in self.sample_paths}
        if (
            len(self.sample_paths) != len(expected_sample_keys)
            or actual_sample_keys != expected_sample_keys
        ):
            raise ValueError("Sample paths must cover every process and selected path index.")
        if any(
            min(path.prices_yen_per_kwh) < self.price_floor_yen_per_kwh
            or max(path.prices_yen_per_kwh) > self.price_cap_yen_per_kwh
            for path in self.sample_paths
        ):
            raise ValueError("Sample-path prices must lie inside the configured price bounds.")

    def to_dict(self) -> dict[str, object]:
        """
        Round only display paths to the specified precision and serialize to JSON-compatible
        dictionaries.
        """
        result = asdict(self)
        result["sample_path_rounding_decimals"] = SAMPLE_PATH_DECIMALS
        result["sample_paths"] = tuple(
            {
                "model": path.model,
                "path_index": path.path_index,
                "prices_yen_per_kwh": tuple(
                    round(value, SAMPLE_PATH_DECIMALS) for value in path.prices_yen_per_kwh
                ),
            }
            for path in self.sample_paths
        )
        return result


def summarize_price_path_behavior(
    paths: ArrayLike,
    model: ProcessName,
    *,
    price_floor_yen_per_kwh: float,
    price_cap_yen_per_kwh: float,
) -> PathBehaviorModelSummary:
    """Return pointwise summaries and only the 500 paths selected independently of outcomes."""
    values = np.asarray(paths, dtype=np.float64)
    if model not in PATH_PROCESS_NAMES:
        raise ValueError(f"Unsupported price process: {model}.")
    if values.ndim != 2 or values.shape[0] < 1 or values.shape[1] != 48:
        raise ValueError("Path behavior requires at least one path with exactly 48 intervals.")
    if not np.isfinite(values).all():
        raise ValueError("Path behavior requires finite prices.")
    if (
        not np.isfinite(price_floor_yen_per_kwh)
        or not np.isfinite(price_cap_yen_per_kwh)
        or price_floor_yen_per_kwh <= 0.0
        or price_floor_yen_per_kwh >= price_cap_yen_per_kwh
        or np.any(values < price_floor_yen_per_kwh)
        or np.any(values > price_cap_yen_per_kwh)
    ):
        raise ValueError("Path behavior requires prices inside valid configured bounds.")

    # Specify interpolation to preserve artifact meaning across NumPy defaults.
    quantiles = np.quantile(values, _QUANTILE_LEVELS, axis=0, method="linear")
    floor_hits = np.mean(values == price_floor_yen_per_kwh, axis=0)
    cap_hits = np.mean(values == price_cap_yen_per_kwh, axis=0)
    rows = tuple(
        PathBehaviorRow(
            model=model,
            slot=slot + 1,
            q05_yen_per_kwh=float(quantiles[0, slot]),
            q25_yen_per_kwh=float(quantiles[1, slot]),
            q50_yen_per_kwh=float(quantiles[2, slot]),
            q75_yen_per_kwh=float(quantiles[3, slot]),
            q95_yen_per_kwh=float(quantiles[4, slot]),
            floor_hit_rate=float(floor_hits[slot]),
            cap_hit_rate=float(cap_hits[slot]),
        )
        for slot in range(48)
    )
    sample_indices = equally_spaced_path_indices(values.shape[0])
    sample_paths = tuple(
        PathBehaviorSamplePath(
            model=model,
            path_index=path_index,
            prices_yen_per_kwh=tuple(float(value) for value in values[path_index]),
        )
        for path_index in sample_indices
    )
    return PathBehaviorModelSummary(rows=rows, sample_paths=sample_paths)
