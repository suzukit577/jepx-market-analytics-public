"""Build a distributable static site from pinned results and the data usage register."""

from __future__ import annotations

import json
import shutil
import tempfile
from importlib.resources import files
from pathlib import Path

from plotly.offline import get_plotlyjs  # type: ignore[import-untyped]

from jepx_market_analytics.presentation.area_models import AreaComparisonResult
from jepx_market_analytics.presentation.dashboard_risk import apply_path_risk_v3
from jepx_market_analytics.presentation.eligibility import load_eligibility
from jepx_market_analytics.presentation.fundamental_value_models import (
    FundamentalValueFigureResult,
)
from jepx_market_analytics.presentation.models import DashboardResult

_DATA_MARKER = "__DASHBOARD_PAYLOAD__"
_LEGACY_ASSETS = ("styles.css", "finding-rules.js", "app.js", "area-comparison.js")
_PLOTLY_ASSET = "plotly.min.js"
_OUTPUT_MARKER = ".jepx-market-dashboard"
_LEGACY_OUTPUT_NAMES = {"index.html", *_LEGACY_ASSETS, _PLOTLY_ASSET}
_ASSETS = (*_LEGACY_ASSETS, "language.js")


def _validate_replaceable_output(output_dir: Path) -> None:
    """Allow replacement only of directories generated here or recognized legacy output."""
    if not output_dir.exists():
        return
    if not output_dir.is_dir():
        raise ValueError(f"Dashboard output is not a directory: {output_dir}")
    names = {path.name for path in output_dir.iterdir()}
    if not names or _OUTPUT_MARKER in names or names == _LEGACY_OUTPUT_NAMES:
        return
    raise ValueError(
        f"Dashboard output contains files not owned by the dashboard builder: {output_dir}"
    )


def _load_result(path: Path) -> DashboardResult:
    """Load pinned JSON results under a strict data contract."""
    return DashboardResult.model_validate_json(path.read_text(encoding="utf-8"))


def _render_index(
    result: DashboardResult,
    eligibility_path: Path,
    area_comparison: AreaComparisonResult,
    fundamental_value: FundamentalValueFigureResult,
) -> str:
    """Embed validated data in a standalone HTML page."""
    payload = result.model_dump(mode="json")
    payload["eligibility"] = load_eligibility(eligibility_path)
    payload["area_comparison"] = area_comparison.model_dump(mode="json")
    payload["fundamental_value"] = fundamental_value.model_dump(mode="json")
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace(
        "</", "<\\/"
    )
    template = (
        files("jepx_market_analytics.presentation.templates")
        .joinpath("index.html")
        .read_text(encoding="utf-8")
    )
    if template.count(_DATA_MARKER) != 1:
        raise ValueError("Dashboard template must contain exactly one data marker.")
    return template.replace(_DATA_MARKER, serialized)


def build_dashboard(
    result_path: Path,
    eligibility_path: Path,
    output_dir: Path,
    area_comparison_path: Path = Path("docs/results/area-comparison-v1.json"),
    fundamental_value_path: Path = Path("docs/results/fundamental-predictive-value-v1.json"),
) -> Path:
    """Write HTML, CSS and JavaScript to one directory after validating inputs."""
    result = apply_path_risk_v3(
        _load_result(result_path), result_path.with_name("path-risk-v3.json")
    )
    area_comparison = AreaComparisonResult.model_validate_json(
        area_comparison_path.read_text(encoding="utf-8")
    )
    fundamental_value = FundamentalValueFigureResult.model_validate_json(
        fundamental_value_path.read_text(encoding="utf-8")
    )
    rendered = _render_index(result, eligibility_path, area_comparison, fundamental_value)
    _validate_replaceable_output(output_dir)

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    template_root = files("jepx_market_analytics.presentation.templates")
    with tempfile.TemporaryDirectory(prefix="dashboard-", dir=output_dir.parent) as temporary:
        staging = Path(temporary)
        (staging / "index.html").write_text(rendered, encoding="utf-8")
        for asset in _ASSETS:
            (staging / asset).write_text(
                template_root.joinpath(asset).read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        # Bundle interactions locally so private builds work without a CDN.
        (staging / _PLOTLY_ASSET).write_text(get_plotlyjs(), encoding="utf-8")
        (staging / _OUTPUT_MARKER).write_text("jepx-market-dashboard-v1\n", encoding="utf-8")
        if output_dir.exists():
            # Replace output only after all checks and file generation succeed.
            _validate_replaceable_output(output_dir)
            shutil.rmtree(output_dir)
        shutil.copytree(staging, output_dir)
    return output_dir
