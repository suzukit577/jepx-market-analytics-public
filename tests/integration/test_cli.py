"""Test installed commands from outside the source tree."""

import subprocess
import sys
from pathlib import Path

import pytest


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    """Run the installed CLI with consistent output capture."""
    return subprocess.run(
        [sys.executable, "-m", "jepx_market_analytics", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_installed_cli_help_describes_each_command_in_english(tmp_path: Path) -> None:
    result = _run(["--help"], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Validate pinned JEPX input settings" in " ".join(result.stdout.split())
    assert not any(
        "\u3040" <= char <= "\u30ff" or "\u4e00" <= char <= "\u9fff" for char in result.stdout
    )


def test_installed_cli_validates_jepx_source(tmp_path: Path) -> None:
    """Validate official data pins without reading market records."""
    config = Path(__file__).resolve().parents[2] / "configs" / "sources" / "jepx-20261003.toml"
    result = _run(["validate-jepx-source", str(config)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Validated settings: source=jepx-spot-20261003" in result.stderr


def test_installed_cli_validates_price_sensitivity(tmp_path: Path) -> None:
    """Validate JEPX price sensitivity settings offline."""
    config = (
        Path(__file__).resolve().parents[2]
        / "configs"
        / "sources"
        / "jepx-price-sensitivity-20261003.toml"
    )
    result = _run(["validate-price-sensitivity-source", str(config)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "source=jepx-price-sensitivity-20261003" in result.stderr


def test_installed_cli_validates_public_archive(tmp_path: Path) -> None:
    """Validate acquisition coverage for all providers offline."""
    config = (
        Path(__file__).resolve().parents[2]
        / "configs"
        / "sources"
        / "public-data-archive-20261012.toml"
    )
    result = _run(["validate-public-archive", str(config)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "archive=public-data-archive-20261012" in result.stderr


def test_installed_cli_validates_warehouse(warehouse_config_path: Path, tmp_path: Path) -> None:
    """Validate multi-source DuckDB build settings through the CLI."""
    result = _run(["validate-market", str(warehouse_config_path)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Validated settings: build=warehouse-baseline-v1" in result.stderr


def test_installed_cli_validates_risk(risk_config_path: Path, tmp_path: Path) -> None:
    """Validate linear exposures and three risk methods through the CLI."""
    result = _run(["validate-risk", str(risk_config_path)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Validated settings: analysis=risk-baseline-v1" in result.stderr


@pytest.mark.parametrize("args", [[], ["validate-risk"], ["train"]])
def test_installed_cli_reports_usage_errors(args: list[str], tmp_path: Path) -> None:
    """Return exit code 2 for missing arguments and unknown commands."""
    result = _run(args, tmp_path)
    assert result.returncode == 2
    assert "usage:" in result.stderr


def test_installed_cli_validates_risk_backtest(
    risk_backtest_config_path: Path, tmp_path: Path
) -> None:
    """Validate the fixed estimation window and evaluation period through the CLI."""
    result = _run(["validate-risk-backtest", str(risk_backtest_config_path)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Validated settings: analysis=risk-backtest-v1" in result.stderr


def test_installed_cli_validates_risk_backtest_without_local_database(tmp_path: Path) -> None:
    """Check public backtest settings in CI without a market state DuckDB."""
    root = Path(__file__).resolve().parents[2]
    config_dir = tmp_path / "configs"
    source_dir = config_dir / "sources"
    source_dir.mkdir(parents=True)
    config = config_dir / "risk-backtest.toml"
    config.write_bytes((root / "configs" / "risk-backtest.toml").read_bytes())
    (source_dir / "jepx-20261003.toml").write_bytes(
        (root / "configs" / "sources" / "jepx-20261003.toml").read_bytes()
    )

    result = _run(["validate-risk-backtest", str(config)], tmp_path)

    assert result.returncode == 0, result.stderr
    assert "database=not-present" in result.stderr


def test_installed_cli_validates_public_market(
    public_warehouse_config_path: Path, tmp_path: Path
) -> None:
    """Check public-only warehouse settings through the CLI."""
    result = _run(["validate-public-market", str(public_warehouse_config_path)], tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Validated settings: build=public-market-v1" in result.stderr


@pytest.mark.parametrize(
    ("command", "filename", "analysis_id"),
    [
        ("validate-eda", "eda.toml", "market-eda-v1"),
        ("validate-forecast", "forecast-v2.toml", "price-forecast-v2"),
        (
            "validate-rolling-forecast",
            "forecast-rolling-v2.toml",
            "price-forecast-rolling-v2",
        ),
        (
            "validate-fundamental-study",
            "forecast-fundamental-study-v1.toml",
            "fundamental-predictive-value-v1",
        ),
        ("validate-topology", "topology.toml", "market-topology-v1"),
        ("validate-path-risk", "path-risk-v3.toml", "path-risk-v3"),
        ("validate-fundamentals", "fundamentals.toml", "market-fundamentals-v1"),
    ],
)
def test_installed_cli_validates_analysis_without_local_database(
    command: str,
    filename: str,
    analysis_id: str,
    tmp_path: Path,
) -> None:
    """Validate published configuration formats in CI without the untracked DuckDB."""
    source = Path(__file__).resolve().parents[2] / "configs" / filename
    config = tmp_path / filename
    config.write_text(
        source.read_text(encoding="utf-8").replace(
            "../data/public-warehouse/market.duckdb",
            "missing-market.duckdb",
        ),
        encoding="utf-8",
    )

    result = _run([command, str(config)], tmp_path)

    assert result.returncode == 0, result.stderr
    assert f"analysis={analysis_id}" in result.stderr
    assert "database=not-present" in result.stderr


def test_installed_cli_builds_and_reads_empty_experiment_registry(tmp_path: Path) -> None:
    """Initialize an index with no artifacts and query the empty result through the same CLI."""
    artifact_root = tmp_path / "artifacts"
    artifact_root.mkdir()
    database = tmp_path / "experiment-registry.duckdb"

    indexed = _run(
        ["index-experiments", str(artifact_root), str(database)],
        tmp_path,
    )
    listed = _run(["list-experiments", str(database)], tmp_path)

    assert indexed.returncode == 0, indexed.stderr
    assert '"runs": 0' in indexed.stdout
    assert listed.returncode == 0, listed.stderr
    assert listed.stdout.strip() == "[]"
