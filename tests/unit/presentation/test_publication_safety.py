"""Check publication boundaries for analytical artifacts and the static site."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from plotly.offline import get_plotlyjs  # type: ignore[import-untyped]

from jepx_market_analytics.presentation.area_models import AreaComparisonResult
from jepx_market_analytics.presentation.builder import _render_index, build_dashboard
from jepx_market_analytics.presentation.fundamental_value_models import (
    FundamentalValueFigureResult,
)
from jepx_market_analytics.presentation.models import DashboardResult

ROOT = Path(__file__).resolve().parents[3]
RESULT = ROOT / "docs" / "results" / "dashboard-public-analysis-v2.json"
ELIGIBILITY = ROOT / "docs" / "sources" / "data-sources.md"
AREA_COMPARISON = ROOT / "docs" / "results" / "area-comparison-v1.json"
FUNDAMENTAL_VALUE = ROOT / "docs" / "results" / "fundamental-predictive-value-v1.json"
PUBLIC_RESULTS = ROOT / "docs" / "results"
PUBLIC_ASSETS = ROOT / "docs" / "assets"
PRESENTATION_TEMPLATES = ROOT / "src" / "jepx_market_analytics" / "presentation" / "templates"

# Check forbidden syntax without embedding actual example values in tests.
_BLOCKED_TEXT = (
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    (
        "GitHub token",
        re.compile(r"\b(?:github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,})\b"),
    ),
    ("OpenAI key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    (
        "credential assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|client[_-]?secret|access[_-]?token|auth[_-]?token|"
            r"password|passwd)[\"']?\s*[:=]\s*[\"']?[^\"'\s,;}]{8,}"
        ),
    ),
    ("credential-bearing URL", re.compile(r"https?://[^/\s:@]+:[^/\s@]+@")),
    ("macOS or Linux home path", re.compile(r"(?<![A-Za-z0-9])/(?:Users|home)/[^/\s\"'<>]+/")),
    ("Windows home path", re.compile(r"(?i)\b[A-Z]:\\Users\\[^\\\s\"'<>]+\\")),
    (
        "temporary local path",
        re.compile(r"(?<![A-Za-z0-9])/(?:private/)?(?:tmp|var/folders)/[^\s\"'<>]+"),
    ),
    ("file URL", re.compile(r"(?i)\bfile://")),
    (
        "non-public data directory",
        re.compile(
            r"(?i)(?<![A-Za-z0-9_])data[/\\](?:raw|bronze|silver|gold|warehouse)(?:[/\\]|\b)"
        ),
    ),
    (
        "local artifact directory",
        re.compile(r'(?i)(?<![A-Za-z0-9_])artifacts(?:[/\\]|\b(?!\.py(?:$|["\s,:;)])))'),
    ),
    (
        "local database",
        re.compile(r"(?i)(?:^|[\"'(\s=])[^\"'\s<>]*\.(?:duckdb|sqlite3?|db)(?:[\"'\s,;)}]|$)"),
    ),
)

_ACTIVE_SVG = (
    (
        "active element",
        re.compile(r"<(?:script|foreignObject|iframe|object|embed)\b", re.IGNORECASE),
    ),
    ("event handler", re.compile(r"\son[a-z]+\s*=", re.IGNORECASE)),
    ("JavaScript URL", re.compile(r"javascript\s*:", re.IGNORECASE)),
    (
        "external href",
        re.compile(
            r"(?:href|xlink:href)\s*=\s*[\"']\s*(?!#|data:image/png;base64,)[^\"']+",
            re.IGNORECASE,
        ),
    ),
    (
        "external CSS URL",
        re.compile(
            r"url\s*\(\s*(?:[\"'](?!#)[^\"']+[\"']|(?!#)[^)'\"\s]+)",
            re.IGNORECASE,
        ),
    ),
)


def _first_party_public_files(site_dir: Path) -> tuple[Path, ...]:
    """Scan only publishable paths and exclude fixtures and local outputs."""
    tracked_outputs = (
        *sorted(PUBLIC_RESULTS.glob("*.json")),
        *sorted(PUBLIC_ASSETS.glob("*.svg")),
        *sorted(PRESENTATION_TEMPLATES.glob("*.js")),
    )
    generated_site = tuple(
        path
        for path in sorted(site_dir.iterdir())
        if path.suffix in {".html", ".css", ".js"} and path.name != "plotly.min.js"
    )
    return (*tracked_outputs, *generated_site)


def _display_path(path: Path, site_dir: Path) -> str:
    """Report failures without absolute paths from personal environments."""
    if path.is_relative_to(ROOT):
        return str(path.relative_to(ROOT))
    return str(Path("generated-site") / path.relative_to(site_dir))


def test_publication_outputs_do_not_expose_private_material(tmp_path: Path) -> None:
    site_dir = build_dashboard(RESULT, ELIGIBILITY, tmp_path / "site", AREA_COMPARISON)
    findings: list[str] = []
    for path in _first_party_public_files(site_dir):
        content = path.read_text(encoding="utf-8")
        for label, pattern in _BLOCKED_TEXT:
            if pattern.search(content):
                findings.append(f"{_display_path(path, site_dir)}: {label}")

    assert not findings, "公開物に非公開情報またはローカル参照があります:\n" + "\n".join(findings)

    # Plotly includes file URL handling upstream. Require exact equality to the pinned dependency.
    plotly_bytes = (site_dir / "plotly.min.js").read_bytes()
    expected_bytes = get_plotlyjs().encode("utf-8")
    assert hashlib.sha256(plotly_bytes).digest() == hashlib.sha256(expected_bytes).digest()


def test_publication_svgs_are_passive_and_self_contained() -> None:
    findings: list[str] = []
    for path in sorted(PUBLIC_ASSETS.glob("*.svg")):
        content = path.read_text(encoding="utf-8")
        for label, pattern in _ACTIVE_SVG:
            if pattern.search(content):
                findings.append(f"{path.relative_to(ROOT)}: {label}")

    assert not findings, "SVGにactive contentまたは外部参照があります:\n" + "\n".join(findings)


def test_dashboard_escapes_free_text_at_script_and_html_boundaries() -> None:
    result = DashboardResult.model_validate_json(RESULT.read_text(encoding="utf-8"))
    area_comparison = AreaComparisonResult.model_validate_json(
        AREA_COMPARISON.read_text(encoding="utf-8")
    )
    fundamental_value = FundamentalValueFigureResult.model_validate_json(
        FUNDAMENTAL_VALUE.read_text(encoding="utf-8")
    )
    injected = '</script><img src=x onerror="alert(1)">'
    poisoned = result.model_copy(update={"limitations": (injected,)})

    rendered = _render_index(poisoned, ELIGIBILITY, area_comparison, fundamental_value)
    assert injected not in rendered
    assert "<\\/script><img src=x onerror=" in rendered

    app_source = (PRESENTATION_TEMPLATES / "app.js").read_text(encoding="utf-8")
    assert (
        "data.limitations.map((item) => `<li>${escapeHtml(sourceLabel(item))}</li>`)" in app_source
    )


def test_artifact_directory_check_distinguishes_public_source_filenames() -> None:
    pattern = dict(_BLOCKED_TEXT)["local artifact directory"]
    for source in (
        "jepx_market_analytics/core/artifacts.py",
        "jepx_market_analytics/studies/artifacts.py",
        "jepx_market_analytics/risk/path_backtest_artifacts.py",
        '{"jepx_market_analytics/core/artifacts.py": "hash"}',
        "source: jepx_market_analytics/core/artifacts.py ",
    ):
        assert pattern.search(source) is None
    for local_path in (
        "artifacts/run/result.json",
        "./artifacts/run/result.json",
        r"artifacts\run\result.json",
        '"artifacts"',
        "artifacts",
        "Outputs are saved in artifacts.",
        "artifacts.py/private.json",
        "artifacts.python",
        "artifacts.pys",
    ):
        assert pattern.search(local_path) is not None
