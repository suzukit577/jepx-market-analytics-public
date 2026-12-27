"""公開文書の入口、分類、相対リンクが崩れていないことを検査する"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from jepx_market_analytics.warehouse.fundamentals.catalog import (
    RELATIONS as FUNDAMENTALS_RELATIONS,
)
from jepx_market_analytics.warehouse.market_catalog_relations import MARKET_RELATIONS

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
JA_DOCS = DOCS / "ja"
SECTIONS = {
    DOCS: (
        "Data infrastructure",
        "Market analysis",
        "Forecast evaluation",
        "Risk evaluation",
        "Additional analyses",
    ),
    JA_DOCS: ("データ基盤", "市場分析", "予測検証", "リスク検証", "補助分析"),
}
READER_ROWS = {
    DOCS: ("Purpose", "Question", "Measures", "Scope of the conclusion"),
    JA_DOCS: ("目的", "確認する必要があること", "見るもの", "この結果から言えること"),
}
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
    "forecast-risk-v1.md",
    "area-comparison-v1.md",
    "fundamental-predictive-value-v1.md",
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


def test_translations_link_to_each_other() -> None:
    """各文書から同じ内容の英語版と日本語版を行き来できることを確かめる"""
    # 出典表はダッシュボードが読み、カタログはコマンドが生成するため、日本語版のパスを維持する
    pairs = [
        (ROOT / "README.md", JA_DOCS / "README.md"),
        (DOCS / "README.md", JA_DOCS / "index.md"),
        (ROOT / "configs/README.md", JA_DOCS / "configs/README.md"),
        (ROOT / "data/README.md", JA_DOCS / "data/README.md"),
        (DOCS / "PROJECT_HISTORY.md", JA_DOCS / "PROJECT_HISTORY.md"),
        (DOCS / "sources/data-sources.en.md", DOCS / "sources/data-sources.md"),
        (DOCS / "results/data-catalog-v1.en.md", DOCS / "results/data-catalog-v1.md"),
        (
            DOCS / "results/fundamentals-data-catalog-v1.en.md",
            DOCS / "results/fundamentals-data-catalog-v1.md",
        ),
    ]
    for directory in ("adr", "design", "guides", "overview", "reference", "results", "sources"):
        for translation in (JA_DOCS / directory).glob("*.md"):
            pairs.append((DOCS / translation.relative_to(JA_DOCS), translation))
    for english, japanese in pairs:
        for source, target in ((english, japanese), (japanese, english)):
            links = LINK_PATTERN.findall(source.read_text(encoding="utf-8"))
            assert any(
                (source.parent / href).resolve() == target for href in links if "://" not in href
            ), source


@pytest.mark.parametrize("base", [DOCS, JA_DOCS], ids=["en", "ja"])
def test_results_readme_is_a_navigational_index(base: Path) -> None:
    """両言語の結果索引で文量と分析の区分を確認する"""
    text = (base / "results" / "README.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 160
    assert all(f"## {heading}" in text.splitlines() for heading in SECTIONS[base])


@pytest.mark.parametrize("base", [DOCS, JA_DOCS], ids=["en", "ja"])
def test_analysis_reports_define_reader_contract(base: Path) -> None:
    """個別分析の目的、確認事項、観測対象、結論の範囲を同じ順序で示す"""
    missing: list[str] = []
    required_rows = READER_ROWS[base]
    heading = "分析の読み方" if base == JA_DOCS else "How to read this analysis"
    for filename in ANALYSIS_RESULT_REPORTS:
        source = base / "results" / filename
        text = source.read_text(encoding="utf-8")
        section = re.search(
            rf"(?ms)^## {heading}\s+(.*?)(?=^## )",
            text,
        )
        if section is None:
            missing.append(f"{filename}: {heading}")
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


@pytest.mark.parametrize("base", [DOCS, JA_DOCS], ids=["en", "ja"])
def test_analysis_overviews_use_the_same_four_questions(base: Path) -> None:
    """公開入口と設計一覧が個別レポートと同じ読み順を使う"""
    header = "| " + " | ".join(READER_ROWS[base]) + " |"
    overview = (ROOT if base == DOCS else base) / "README.md"
    for source in (overview, base / "design" / "analysis-design.md"):
        assert header in source.read_text(encoding="utf-8")


@pytest.mark.parametrize("base", [DOCS, JA_DOCS], ids=["en", "ja"])
def test_analysis_indexes_link_to_the_project_sections(base: Path) -> None:
    """5区分をoverviewで定義し、各言語の公開入口と結果索引から参照する"""
    project = (base / "overview" / "project.md").read_text(encoding="utf-8")
    results = (base / "results" / "README.md").read_text(encoding="utf-8")
    overview = (ROOT if base == DOCS else base) / "README.md"
    readme = overview.read_text(encoding="utf-8")
    section = "プロジェクトの構成" if base == JA_DOCS else "Project structure"
    anchor = section.lower().replace(" ", "-")
    path = f"overview/project.md#{anchor}"
    prefix = "docs/" if base == DOCS else ""

    assert f"## {section}" in project.splitlines()
    assert all(f"### {heading}" in project.splitlines() for heading in SECTIONS[base])
    assert f"({prefix}{path})" in readme
    assert f"(../{path})" in results


@pytest.mark.parametrize("base", [DOCS, JA_DOCS], ids=["en", "ja"])
def test_repository_map_connects_purpose_inputs_and_outputs(base: Path) -> None:
    """各言語の案内から目的、コード、成果物をたどれることを確認する"""
    text = (base / "overview" / "repository-map.md").read_text(encoding="utf-8")
    required_headings = (
        (
            "## 目的",
            "## 提供する3つの成果物",
            "## 入力から公開結果まで",
            "## 分析ごとの対応",
            "## 成果物の置き場所",
            "## コードの読み方",
            "## 目的別の読み始め",
        )
        if base == JA_DOCS
        else (
            "## Purpose",
            "## Three groups of outputs",
            "## From inputs to published results",
            "## Research questions, inputs and outputs",
            "## Artifact locations",
            "## Reading the code",
            "## Where to start",
        )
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


@pytest.mark.parametrize("base", [DOCS, JA_DOCS], ids=["en", "ja"])
def test_gold_data_model_covers_catalogued_views(base: Path) -> None:
    """公開warehouseのGoldビューをER図とrelation定義から漏らさない"""
    text = (base / "design" / "gold-data-model.md").read_text(encoding="utf-8")
    expected = {
        spec.qualified_name
        for spec in (*MARKET_RELATIONS, *FUNDAMENTALS_RELATIONS)
        if spec.schema == "gold"
    }
    missing = sorted(name for name in expected if f"`{name}`" not in text)

    assert "```mermaid\nerDiagram" in text
    if base == JA_DOCS:
        assert "## 中核Goldのrelation定義" in text
        assert "## ファンダメンタルズ拡張Goldのrelation定義" in text
    else:
        assert "## Core Gold relations" in text
        assert "## Extended Gold relations" in text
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


@pytest.mark.parametrize("base", [DOCS, JA_DOCS], ids=["en", "ja"])
def test_archived_results_use_public_files(base: Path) -> None:
    """旧コードの取得を求めず、日英の照合値を公開済みJSONと比べる"""
    import hashlib

    for name in (
        "area-comparison-v1",
        "price-forecast-v1",
        "price-forecast-fundamentals-v1",
        "price-forecast-rolling-v1",
        "path-risk-v1",
        "path-risk-v2",
    ):
        report = (base / "results" / f"{name}.md").read_text()
        archived = DOCS / "results" / f"{name}.json"
        assert "git worktree add" not in report
        assert hashlib.sha256(archived.read_bytes()).hexdigest() in report
        assert archived.relative_to(ROOT).as_posix() in report
