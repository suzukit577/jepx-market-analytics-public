"""Declare core market catalog relations and their row granularity."""

from jepx_market_analytics.warehouse.catalog_contracts import RelationSpec

MARKET_RELATIONS = (
    RelationSpec(
        "bronze",
        "source_snapshot",
        "table",
        "取得ファイル1版",
        "入力版、ハッシュ、取得時刻を追跡する",
    ),
    RelationSpec(
        "silver",
        "market_interval",
        "table",
        "受渡30分コマ",
        "JEPX価格、入札量、約定量を検査済みの型で保持する",
    ),
    RelationSpec(
        "silver",
        "price_sensitivity_interval",
        "table",
        "受渡30分コマ",
        "売買量変化に対する仮想システムプライスを保持する",
    ),
    RelationSpec(
        "silver",
        "interconnector_flow_interval",
        "table",
        "連系線・5分値",
        "OCCTOの潮流、空容量、計画潮流を保持する",
    ),
    RelationSpec(
        "gold", "area_price", "view", "エリア・受渡30分コマ", "9エリア価格をlong形式で参照する"
    ),
    RelationSpec(
        "gold", "daily_market", "view", "受渡日", "価格、約定量、最大エリア差を日次集計する"
    ),
    RelationSpec("gold", "daily_price_sensitivity", "view", "受渡日", "価格感応度を日次集計する"),
    RelationSpec(
        "gold",
        "price_sensitivity",
        "view",
        "受渡30分コマ",
        "実績システム価格との差と感応度を計算する",
    ),
    RelationSpec(
        "reference",
        "interconnector_boundary",
        "table",
        "分析境界",
        "連系線またはフェンスの向きと名称を定義する",
    ),
    RelationSpec(
        "reference",
        "interconnector_boundary_area",
        "table",
        "分析境界・側・エリア",
        "境界の送電側と受電側を定義する",
    ),
    RelationSpec(
        "gold",
        "interconnector_market_interval",
        "view",
        "連系線・受渡30分コマ",
        "5分潮流を市場コマへ集約する",
    ),
    RelationSpec(
        "reference",
        "interconnector_market_parameter",
        "table",
        "構築版",
        "混雑と価格差の判定閾値を固定する",
    ),
    RelationSpec(
        "gold",
        "interconnector_market_state",
        "view",
        "分析境界・受渡30分コマ",
        "混雑、方向別価格差、価格感応度を結合する",
    ),
)
