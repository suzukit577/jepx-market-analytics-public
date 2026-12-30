"""Validate common inputs, preprocessing and evaluation settings for four TDA applications."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from jepx_market_analytics.core.config import (
    ConfigPath,
    ConfigSection,
    IsoDate,
    OutputConfig,
    PositiveInt,
    Probability,
    Sha256,
    load_toml_model,
    verify_database_fingerprint,
)
from jepx_market_analytics.topology.daily_curve import NormalizationMode
from jepx_market_analytics.topology.market_structure import MarketPreprocessing


class TopologyWindow(ConfigSection):
    """Specify public price periods and the area used for TDA."""

    delivery_start: IsoDate
    delivery_end: IsoDate
    target_area: Literal[
        "system",
        "hokkaido",
        "tohoku",
        "tokyo",
        "chubu",
        "hokuriku",
        "kansai",
        "chugoku",
        "shikoku",
        "kyushu",
    ]

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        """Require the analysis start to precede its end."""
        if self.delivery_start >= self.delivery_end:
            raise ValueError("delivery_start must precede delivery_end.")
        return self


class DailyCurveConfig(ConfigSection):
    """Specify daily curve PH preprocessing, similarity and fixed query dates."""

    normalization: NormalizationMode
    distance: Literal["bottleneck"]
    top_k: PositiveInt
    query_dates: list[IsoDate] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_queries(self) -> Self:
        """Order distinct dates to avoid repeated queries."""
        if self.query_dates != sorted(set(self.query_dates)):
            raise ValueError("query_dates must be unique and sorted.")
        return self


class TopologyForecastConfig(ConfigSection):
    """Set folds, spike definitions and inference options for TDA feature comparisons."""

    cross_validation_splits: PositiveInt
    spike_quantile: Probability
    bootstrap_confidence_level: Probability
    bootstrap_block_length_days: PositiveInt
    bootstrap_resamples: PositiveInt
    bootstrap_random_seed: PositiveInt

    @model_validator(mode="after")
    def validate_evaluation(self) -> Self:
        """Require multiple folds and an upper quantile."""
        if self.cross_validation_splits < 2:
            raise ValueError("cross_validation_splits must be at least 2.")
        if self.spike_quantile <= 0.5:
            raise ValueError("spike_quantile must exceed 0.5.")
        if self.bootstrap_confidence_level <= 0.5:
            raise ValueError("bootstrap_confidence_level must exceed 0.5.")
        if self.bootstrap_resamples < 1_000:
            raise ValueError("bootstrap_resamples must be at least 1000.")
        return self


class RegimeConfig(ConfigSection):
    """Specify lookback windows and point cloud size for delay embedding Rips PH."""

    window_days: PositiveInt
    embedding_dimension: PositiveInt
    delay_slots: PositiveInt
    subsample_stride: PositiveInt
    normalization: NormalizationMode
    event_dates: list[IsoDate]

    @model_validator(mode="after")
    def validate_embedding(self) -> Self:
        """Require dimensions that can represent loops, multiday windows and unique event dates."""
        if self.window_days < 2:
            raise ValueError("window_days must be at least 2.")
        # Use at least three dimensions because two-peak JEPX curves can self-intersect in two
        # dimensions.
        if self.embedding_dimension < 3:
            raise ValueError("embedding_dimension must be at least 3.")
        if self.event_dates != sorted(set(self.event_dates)):
            raise ValueError("event_dates must be unique and sorted.")
        return self


class MarketStructureConfig(ConfigSection):
    """Set the aggregation period for area correlation distances."""

    frequency: Literal["month"]
    preprocessing: MarketPreprocessing


class TopologyConfig(ConfigSection):
    """Combine settings for rebuilding all four analyses from one pinned DuckDB."""

    analysis_id: Literal["market-topology-v1"]
    database: ConfigPath
    database_fingerprint: Sha256
    window: TopologyWindow
    daily_curve: DailyCurveConfig
    forecast: TopologyForecastConfig
    regime: RegimeConfig
    market_structure: MarketStructureConfig
    output: OutputConfig

    @model_validator(mode="after")
    def validate_selected_dates(self) -> Self:
        """Keep query dates and events within the fixed analysis period."""
        selected = (*self.daily_curve.query_dates, *self.regime.event_dates)
        if any(
            current < self.window.delivery_start or current > self.window.delivery_end
            for current in selected
        ):
            raise ValueError("Selected topology dates must lie inside the analysis window.")
        return self


def load_topology_config(path: Path, *, verify_database: bool = True) -> TopologyConfig:
    """Parse TOML strictly and check relative paths and optionally the DuckDB version."""
    config_path, config = load_toml_model(path, TopologyConfig, label="topology")

    # Resolve inputs and outputs relative to the configuration file across working directories.
    base = config_path.parent
    config.database = (base / config.database).resolve()
    config.output.run_dir = (base / config.output.run_dir).resolve()
    if verify_database:
        verify_database_fingerprint(config.database, config.database_fingerprint, label="Topology")
    return config
