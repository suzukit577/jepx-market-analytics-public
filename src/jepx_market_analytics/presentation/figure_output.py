"""公開文書用SVGの保存とアクセシビリティ契約を管理する"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

from matplotlib import pyplot as plt
from matplotlib.figure import Figure


def _add_svg_accessibility(payload: str, *, description: str) -> str:
    """Matplotlib SVGへ標準の説明要素と参照関係を追加する"""
    payload, root_count = re.subn(
        r"<svg\s",
        '<svg role="img" aria-labelledby="svg-title svg-desc" ',
        payload,
        count=1,
    )
    title_pattern = r"<title>(?P<value>.*?)</title>"
    title_match = re.search(title_pattern, payload, flags=re.DOTALL)
    if root_count != 1 or title_match is None:
        raise ValueError("Generated SVG must contain one root element and one title.")
    accessible = (
        f'<title id="svg-title">{title_match.group("value")}</title>\n'
        f' <desc id="svg-desc">{escape(description, quote=False)}</desc>'
    )
    return re.sub(title_pattern, accessible, payload, count=1, flags=re.DOTALL)


def save_svg(
    fig: Figure,
    output_path: Path,
    *,
    title: str,
    description: str,
    source: str = "日本卸電力取引所（JEPX）公表データ",
) -> Path:
    """出典、非公式表示、説明要素を付け、自己完結SVGとして保存する"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # SVGだけが転載されても由来と作成主体を判別できるよう、図の内側へ表示する
    fig.text(
        0.01,
        0.004,
        f"出典：{source}を加工して作成。",
        ha="left",
        va="bottom",
        fontsize=5.5,
        color="#666666",
    )
    fig.text(
        0.99,
        0.004,
        "個人による非公式分析。各データ提供機関とは無関係。",
        ha="right",
        va="bottom",
        fontsize=5.5,
        color="#666666",
    )
    fig.savefig(
        output_path,
        format="svg",
        metadata={
            "Title": title,
            "Description": description,
            "Creator": "Independent market analysis",
            # 生成時刻は分析内容と無関係なので、成果物の再現性を優先して除外する
            "Date": None,
        },
    )
    # 描画資源を解放し、大量生成時にfigureが蓄積しないようにする
    plt.close(fig)
    payload = output_path.read_text(encoding="utf-8")
    payload = _add_svg_accessibility(payload, description=description)
    # MatplotlibのSVG pathは行末空白を含むため、Git差分の品質検査に合わせて正規化する
    normalized = "\n".join(line.rstrip() for line in payload.splitlines()) + "\n"
    output_path.write_text(normalized, encoding="utf-8")
    return output_path
