"""Test figure conventions and SVG accessibility."""

from pathlib import Path

from matplotlib import pyplot as plt

from jepx_market_analytics.presentation.figure_overview import build_analysis_overview_figure
from jepx_market_analytics.presentation.figure_style import (
    publication_style,
    save_svg,
    set_figure_title,
    set_panel_title,
)


def test_save_svg_adds_standard_accessible_description(tmp_path: Path) -> None:
    """Check that Matplotlib SVGs reference standard title and description elements."""
    with publication_style():
        fig, ax = plt.subplots()
        ax.plot((0, 1), (0, 1))
        output = save_svg(
            fig,
            tmp_path / "figure.svg",
            title="検証図",
            description="価格 & 取引量の比較",
        )

    payload = output.read_text(encoding="utf-8")
    assert '<svg role="img" aria-labelledby="svg-title svg-desc"' in payload
    assert '<title id="svg-title">検証図</title>' in payload
    assert '<desc id="svg-desc">価格 &amp; 取引量の比較</desc>' in payload


def test_common_titles_identify_panels_without_asserting_results() -> None:
    """Check that shared helpers establish consistent figure and panel title hierarchy."""
    with publication_style():
        fig, ax = plt.subplots()
        set_figure_title(fig, "予測誤差の比較", subtitle="同じ評価期間")
        set_panel_title(ax, "a", "平均MAE")

    assert "予測誤差の比較" in {text.get_text() for text in fig.texts}
    assert ax.get_title(loc="left") == "(a) 平均MAE"
    plt.close(fig)


def test_publication_style_uses_a_japanese_gothic_font_stack() -> None:
    """Check that text, axes and legends resolve to the same sans-serif typeface."""
    with publication_style():
        assert plt.rcParams["font.family"] == ["sans-serif"]
        assert plt.rcParams["font.sans-serif"][:4] == [
            "Hiragino Sans",
            "Hiragino Kaku Gothic ProN",
            "Yu Gothic",
            "Noto Sans CJK JP",
        ]
        assert plt.rcParams["mathtext.fontset"] == "dejavusans"


def test_overview_uses_svg_desc_element(tmp_path: Path) -> None:
    """Require schematics to use the same standard descriptions as Matplotlib plots."""
    output = build_analysis_overview_figure(tmp_path / "overview.svg")
    payload = output.read_text(encoding="utf-8")

    assert '<desc id="description">' in payload
    assert "<description" not in payload
    assert "分析パイプラインと公開成果物" in payload
