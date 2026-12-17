"""分析目的ごとに固定した公式公開データの取得順を調整する"""

from __future__ import annotations

from jepx_market_analytics.data.jepx_archive import acquire_annual_jepx, acquire_daily_jepx
from jepx_market_analytics.data.jma_archive import (
    acquire_jma_forecasts,
    acquire_jma_observations,
)
from jepx_market_analytics.data.occto_archive import acquire_occto_archive
from jepx_market_analytics.data.public_archive_config import PublicArchiveConfig


def acquire_public_archive(config: PublicArchiveConfig, group: str) -> dict[str, int]:
    """指定groupまたは全groupの取得を実行し、確認済みファイル数を返す"""
    results: dict[str, int] = {}
    if group in {"all", "jepx-annual"}:
        results["jepx-annual"] = acquire_annual_jepx(config.jepx)
    if group in {"all", "jepx-daily"}:
        results["jepx-daily"] = acquire_daily_jepx(config.jepx)
    if group in {"all", "occto"}:
        results["occto"] = acquire_occto_archive(config.occto)
    if group in {"all", "jma-observation"}:
        results["jma-observation"] = acquire_jma_observations(config.jma_observation)
    if group in {"all", "jma-forecast"}:
        results["jma-forecast"] = acquire_jma_forecasts(config.jma_forecast)
    return results
