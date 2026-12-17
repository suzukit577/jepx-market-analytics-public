"""公開文書の入口、分類、相対リンクが崩れていないことを検査する"""

from __future__ import annotations

import re
from pathlib import Path

from jepx_market_analytics.warehouse.fundamentals.catalog import (
    RELATIONS as FUNDAMENTALS_RELATIONS,
)
from jepx_market_analytics.warehouse.market_catalog_relations import MARKET_RELATIONS

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
EXPECTED_SECTIONS = {
    "adr",
    "assets",
    "design",
    "guides",
    "ja",
    "overview",
    "reference",
    "results",
    "sources",
}
LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
ANALYSIS_RESULT_REPORTS = (
    "area-comparison-v1.md",
    "fundamentals-eda-v1.md",
    "interconnector-data-v1.md",
    "interconnector-market-state-v1.md",
    "market-eda-v1.md",
    "market-overview-v1.md",
    "market-topology-v1.md",
    "path-risk-v1.md",
    "path-risk-v2.md",
    "path-risk-v3.md",
    "price-forecast-fundamentals-v1.md",
    "price-forecast-rolling-v1.md",
    "price-forecast-v1.md",
    "price-sensitivity-v1.md",
    "risk-backtest-v1.md",
    "risk-baseline-v1.md",
)


def _public_markdown() -> tuple[Path, ...]:
    """公開対象として相対リンクを検査するMarkdownを返す"""
    roots = (
        ROOT / "README.md",
        ROOT / "CHANGELOG.md",
        ROOT / "AGENTS.md",
        ROOT / "configs" / "README.md",
        ROOT / "data" / "README.md",
    )
    return (*roots, *sorted(DOCS.rglob("*.md")))


def test_documentation_uses_audience_oriented_sections() -> None:
    """docs直下を公開入口と開発履歴の要約に限定する"""
    sections = {path.name for path in DOCS.iterdir() if path.is_dir()}
    root_markdown = {path.name for path in DOCS.glob("*.md")}
    assert sections == EXPECTED_SECTIONS
    assert root_markdown == {"README.md", "PROJECT_HISTORY.md"}


def test_public_markdown_links_resolve() -> None:
    """文書を移動した後も、リポジトリ内の参照先が存在することを保証する"""
    missing: list[str] = []
    for source in _public_markdown():
        text = source.read_text(encoding="utf-8")
        for target in LINK_PATTERN.findall(text):
            path = target.split("#", 1)[0]
            if not path or "://" in path or path.startswith("mailto:"):
                continue
            # 文書移動で壊れやすい相対パスを全公開文書で検査する
            if not (source.parent / path).resolve().exists():
                missing.append(f"{source.relative_to(ROOT)} -> {target}")
    assert not missing, "Broken Markdown links:\n" + "\n".join(missing)


def test_portfolio_readme_stays_focused() -> None:
    """公開入口を代表結果と再現方法へ絞る"""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    required_en = (
        "## Quick start",
        "## What you can explore",
        "## Study design",
        "## Main results",
        "## Additional analyses",
        "## Reproducing the results",
        "## Software",
        "## Limitations and next steps",
    )
    assert len(text.splitlines()) <= 140
    assert all(heading in text for heading in required_en)
    assert "(docs/ja/README.md)" in text
    text = (DOCS / "ja" / "README.md").read_text(encoding="utf-8")
    assert "(../../README.md)" in text
    required = (
        "## クイックスタート",
        "## このリポジトリが提供するもの",
        "## 分析の構成",
        "## 主な分析結果",
        "## 補助分析",
        "## 成果物と再現性",
        "## 技術構成",
        "## 制約と次の検証",
    )
    assert len(text.splitlines()) <= 140
    assert all(heading in text for heading in required)


def test_results_readme_is_a_navigational_index() -> None:
    """結果索引が個別レポートの内容を再掲して肥大化することを防ぐ"""
    text = (DOCS / "results" / "README.md").read_text(encoding="utf-8")
    required = (
        "## データ基盤",
        "## 市場分析",
        "## 予測検証",
        "## リスク検証",
        "## 補助分析",
    )
    assert len(text.splitlines()) <= 160
    assert all(heading in text for heading in required)


def test_analysis_reports_define_reader_contract() -> None:
    """個別分析の目的、確認事項、観測対象、結論の範囲を同じ順序で示す"""
    missing: list[str] = []
    required_rows = (
        "目的",
        "確認する必要があること",
        "見るもの",
        "この結果から言えること",
    )
    for filename in ANALYSIS_RESULT_REPORTS:
        source = DOCS / "results" / filename
        text = source.read_text(encoding="utf-8")
        section = re.search(
            r"(?ms)^## 分析の読み方\s+(.*?)(?=^## )",
            text,
        )
        if section is None:
            missing.append(f"{filename}: 分析の読み方")
            continue
        positions = [section.group(1).find(f"| {label} |") for label in required_rows]
        if any(position < 0 for position in positions) or positions != sorted(positions):
            missing.append(f"{filename}: {' -> '.join(required_rows)}")
    assert not missing, "Missing or unordered reader contract:\n" + "\n".join(missing)


def test_dashboard_analysis_sections_define_reader_contract() -> None:
    """ダッシュボードでも各分析の目的から結論の範囲までを明示する"""
    template = (
        ROOT / "src" / "jepx_market_analytics" / "presentation" / "templates" / "index.html"
    ).read_text(encoding="utf-8")
    missing: list[str] = []
    for section_id in ("market", "structure", "regional", "forecast", "risk", "fundamentals"):
        section = re.search(
            rf'(?s)<section class="section" id="{section_id}">(.*?)</section>',
            template,
        )
        if section is None or not all(
            f"<dt>{label}</dt>" in section.group(1)
            for label in ("Purpose", "Question", "Measures", "Scope")
        ):
            missing.append(section_id)
    assert not missing, "Missing dashboard reader contract: " + ", ".join(missing)


def test_analysis_overviews_use_the_same_four_questions() -> None:
    """公開入口と設計一覧が個別レポートと同じ読み順を使う"""
    expected_header = "| 目的 | 確認する必要があること | 見るもの | この結果から言えること |"
    english_header = "| Purpose | Question | Measures | Scope of the conclusion |"
    assert english_header in (ROOT / "README.md").read_text(encoding="utf-8")
    for source in (DOCS / "ja" / "README.md", DOCS / "design" / "analysis-design.md"):
        assert expected_header in source.read_text(encoding="utf-8")


def test_public_analysis_map_keeps_one_canonical_classification() -> None:
    """5区分をoverviewで定義し、公開入口と結果索引から参照する"""
    project = (DOCS / "overview" / "project.md").read_text(encoding="utf-8")
    results = (DOCS / "results" / "README.md").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    categories = (
        "### データ基盤",
        "### 市場分析",
        "### 予測検証",
        "### リスク検証",
        "### 補助分析",
    )

    assert all(heading in project for heading in categories)
    assert "docs/overview/project.md#プロジェクトの構成" in readme
    assert "../overview/project.md#プロジェクトの構成" in results


def test_repository_map_connects_purpose_inputs_and_outputs() -> None:
    """公開読者が目的からコードと成果物まで一続きにたどれることを保証する"""
    text = (DOCS / "overview" / "repository-map.md").read_text(encoding="utf-8")
    required_headings = (
        "## 目的",
        "## 提供する3つの成果物",
        "## 入力から公開結果まで",
        "## 分析ごとの対応",
        "## 成果物の置き場所",
        "## コードの読み方",
        "## 目的別の読み始め",
    )
    required_paths = (
        "configs/",
        "src/jepx_market_analytics/",
        "data/",
        "artifacts/",
        "docs/results/",
        "docs/assets/",
        "site/",
        "tests/",
    )

    assert all(heading in text for heading in required_headings)
    assert all(path in text for path in required_paths)


def test_gold_data_model_covers_catalogued_views() -> None:
    """公開warehouseのGoldビューをER図とrelation定義から漏らさない"""
    text = (DOCS / "design" / "gold-data-model.md").read_text(encoding="utf-8")
    expected = {
        spec.qualified_name
        for spec in (*MARKET_RELATIONS, *FUNDAMENTALS_RELATIONS)
        if spec.schema == "gold"
    }
    missing = sorted(name for name in expected if f"`{name}`" not in text)

    assert "```mermaid\nerDiagram" in text
    assert "## 中核Goldのrelation定義" in text
    assert "## ファンダメンタルズ拡張Goldのrelation定義" in text
    assert not missing, "Missing Gold relations: " + ", ".join(missing)


def test_math_uses_github_compatible_boundaries() -> None:
    """数式がGitHubで誤解釈されず、安全に描画できる記法を維持する"""
    invalid_display: list[str] = []
    invalid_inline: list[str] = []
    invalid_macros: list[str] = []
    for source in _public_markdown():
        text = source.read_text(encoding="utf-8")
        if re.search(r"(?m)^\$\$$", text):
            invalid_display.append(str(source.relative_to(ROOT)))
        prose = re.sub(r"`[^`\n]*`", lambda match: " " * len(match.group()), text)
        inline_math = list(re.finditer(r"(?<!\$)\$[^$\n]+\$(?!\$)", prose))
        display_math = re.findall(r"```math\n(.*?)\n```", text, flags=re.DOTALL)
        if any(r"\operatorname" in expression for expression in display_math) or any(
            r"\operatorname" in match.group() for match in inline_math
        ):
            invalid_macros.append(str(source.relative_to(ROOT)))
        for match in inline_math:
            before = prose[match.start() - 1] if match.start() else " "
            after = prose[match.end()] if match.end() < len(prose) else " "
            if not before.isspace() or not after.isspace():
                invalid_inline.append(str(source.relative_to(ROOT)))
                break
    assert not invalid_display, "Use fenced math blocks in: " + ", ".join(invalid_display)
    assert not invalid_inline, "Separate inline math from prose in: " + ", ".join(invalid_inline)
    assert not invalid_macros, "Replace unsupported math macros in: " + ", ".join(invalid_macros)
