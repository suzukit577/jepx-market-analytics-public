"use strict";

const data = window.__DASHBOARD_DATA__;
const integer = new Intl.NumberFormat("ja-JP", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("ja-JP", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat("ja-JP", { style: "percent", maximumFractionDigits: 1 });
const areaNames = { hokkaido: "北海道", tohoku: "東北", tokyo: "東京", chubu: "中部", hokuriku: "北陸", kansai: "関西", chugoku: "中国", shikoku: "四国", kyushu: "九州" };
const methodNames = { historical: "ヒストリカル", ewma_filtered_historical: "EWMAフィルタード・ヒストリカル", season_time_historical: "季節・時間帯別ヒストリカル", variance_covariance: "分散共分散", gaussian_monte_carlo: "正規モンテカルロ" };
const backtestMethodOrder = ["historical", "ewma_filtered_historical", "season_time_historical", "variance_covariance", "gaussian_monte_carlo"];
const conditionMethodNames = { historical: "無条件", ewma_filtered_historical: "EWMA", season_time_historical: "季節・時間帯別" };
const forecastNames = { ridge: "Ridge", lightgbm: "LightGBM", mlp: "全結合NN", naive_previous_day: "前日同コマ", naive_previous_week: "前週同コマ", naive_seasonal_median: "曜日・コマ中央値" };
const pathNames = { day_vector_bootstrap: "乗法再標本化", day_vector_bootstrap_additive: "加法再標本化", filtered_day_vector_bootstrap: "EWMA再標本化", factor_gaussian: "因子正規", daily_ou: "日次OU" };
const factorNames = { demand: "需要", temperature: "気温", wind_speed: "風速", solar_radiation: "日射量", gas_generation: "ガス火力", coal_generation: "石炭火力", oil_generation: "石油火力", nuclear_generation: "原子力", hydro_generation: "水力", wind_generation: "風力", solar_generation: "太陽光", coal_import: "石炭輸入単価", crude_oil_import: "原油輸入単価", lng_import: "LNG輸入単価" };
const decisionClasses = { 採用: "adopt", 採用予定: "plan", 条件付き: "conditional", 保留: "hold", 個別審査: "review", 対象外: "exclude" };
const plotly = window.Plotly;
if (!plotly) throw new Error("Plotly bundle was not loaded.");
const findingRules = window.dashboardFindingRules;
if (!findingRules) throw new Error("Dashboard finding rules were not loaded.");

const plotConfig = {
  responsive: true,
  displaylogo: false,
  displayModeBar: "hover",
  showSendToCloud: false,
  modeBarButtonsToRemove: ["lasso2d", "select2d", "sendDataToCloud"],
  toImageButtonOptions: { format: "svg", filename: "jepx-market-analytics" },
};
const plotColors = {
  primary: "#1f4e79",
  secondary: "#687f8f",
  adverse: "#9b4a32",
  divergingLow: "#b35806",
  divergingHigh: "#2166ac",
  reference: "#4d4d4d",
  lightReference: "#c7c7c7",
  grid: "#dddddd",
  ink: "#111111",
  muted: "#4f4f4f",
};
const plotLineWidths = { data: 1.1, reference: 0.8, grid: 0.45 };

function plotLayout(height) {
  return {
    height,
    margin: { l: 58, r: 20, t: 12, b: 48 },
    paper_bgcolor: "#ffffff",
    plot_bgcolor: "#ffffff",
    font: { family: '"Hiragino Sans", "Hiragino Kaku Gothic ProN", "Yu Gothic", "Noto Sans CJK JP", "Helvetica Neue", Arial, sans-serif', color: plotColors.ink, size: 11 },
    hoverlabel: { bgcolor: "#ffffff", bordercolor: plotColors.grid, font: { color: plotColors.ink } },
    hovermode: "closest",
  };
}

function plotAxis(title, overrides = {}) {
  const axis = {
    automargin: true,
    gridcolor: plotColors.grid,
    gridwidth: plotLineWidths.grid,
    linecolor: plotColors.lightReference,
    linewidth: plotLineWidths.reference,
    showgrid: true,
    showline: true,
    tickcolor: plotColors.lightReference,
    tickfont: { color: plotColors.muted },
    zeroline: false,
    ...overrides,
  };
  if (title) axis.title = { text: title, font: { color: plotColors.muted, size: 11 }, standoff: 8 };
  return axis;
}

function escapeHtml(value) {
  const characters = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value).replace(/[&<>"']/g, (character) => characters[character]);
}

function setText(id, value) {
  document.getElementById(id).textContent = value;
}

function renderMetadata() {
  setText("period", `${data.period.start} – ${data.period.end}`);
  setText("interconnector-period", `${data.interconnector.period.start} – ${data.interconnector.period.end}`);
  setText("providers", data.providers.join(" / "));
  setText("executed-on", data.executed_on);
  setText("attribution", `出典：${data.attribution}。`);
  document.getElementById("limitations").innerHTML = data.limitations.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
}

function renderKpis() {
  const market = data.market;
  const items = [
    ["平均システムプライス", decimal.format(market.mean_system_price_yen_per_kwh), "円/kWh"],
    ["最高システムプライス", decimal.format(market.max_system_price_yen_per_kwh), "円/kWh"],
    ["平均約定量", integer.format(market.mean_matched_mwh), "MWh / コマ"],
    ["エリア差発生率", percent.format(market.any_area_basis_rate), `${integer.format(market.intervals)}コマ`],
  ];
  document.getElementById("market-kpis").innerHTML = items.map(([label, value, unit]) => `
    <div><dt>${label}</dt><dd><span class="summary-value">${value}</span><small>${unit}</small></dd></div>
  `).join("");
  setText("market-statement", `少なくとも1エリアの価格がシステムプライスと異なるコマは全体の${percent.format(market.any_area_basis_rate)}を占め、全国共通価格だけでは地域別エクスポージャーを十分に表せません。ただし、この値は公式な市場分断率または連系線混雑率ではありません。`);
}

// 固定結果だけを渡し、表示時に提供元や分析APIへ接続しない
function renderMonthlyChart() {
  const points = data.market.monthly;
  const layout = {
    ...plotLayout(290),
    showlegend: false,
    hovermode: "x unified",
    xaxis: plotAxis("", { type: "date", showgrid: false, tickformat: "%Y-%m" }),
    yaxis: plotAxis("円/kWh"),
  };
  plotly.newPlot("monthly-chart", [{
    x: points.map((point) => point.month),
    y: points.map((point) => point.mean_system_price_yen_per_kwh),
    type: "scatter",
    mode: "lines",
    line: { color: plotColors.primary, width: plotLineWidths.data },
    hovertemplate: "%{x|%Y-%m}<br>%{y:.2f} 円/kWh<extra></extra>",
  }], layout, plotConfig);
}

function renderAreas() {
  const points = [...data.market.areas].sort((left, right) => right.mean_absolute_basis_yen_per_kwh - left.mean_absolute_basis_yen_per_kwh);
  const layout = {
    ...plotLayout(360),
    margin: { l: 58, r: 18, t: 8, b: 42 },
    showlegend: false,
    xaxis: plotAxis("円/kWh", { rangemode: "tozero" }),
    yaxis: plotAxis("", { autorange: "reversed", showgrid: false }),
  };
  plotly.newPlot("area-bars", [{
    x: points.map((point) => point.mean_absolute_basis_yen_per_kwh),
    y: points.map((point) => areaNames[point.area]),
    type: "bar",
    orientation: "h",
    marker: { color: plotColors.primary },
    hovertemplate: "%{y}<br>%{x:.2f} 円/kWh<extra></extra>",
  }], layout, plotConfig);
}

function renderInterconnector() {
  const value = data.interconnector;
  setText("structure-statement", `容量を確認できたコマでは、連系線が混雑したときに価格分離が大幅に多く、連系線状態は地域価格差を整理する重要な記述軸です（混雑時${percent.format(value.congested_price_separation_rate)}、非混雑時${percent.format(value.uncongested_price_separation_rate)}）。ただし同時点比較であり、混雑が価格差を生む因果効果は識別していません。`);
  setText("structure-note", `${integer.format(value.analysis_eligible_rows)}行のうち${integer.format(value.congestion_classified_rows)}行で混雑状態を分類。容量0の${integer.format(value.capacity_unavailable_rows)}行は「容量判定不能」として混雑・非混雑率から除外しています。複数エリア側の価格が一致しない${integer.format(value.ambiguous_boundary_price_rows)}行は境界価格を計算していません。`);
  const states = [
    ["混雑", value.congested_price_separation_rate, value.mean_abs_spread_when_congested_yen_per_kwh, value.mean_sensitivity_when_congested_yen_per_kwh],
    ["非混雑", value.uncongested_price_separation_rate, value.mean_abs_spread_when_uncongested_yen_per_kwh, value.mean_sensitivity_when_uncongested_yen_per_kwh],
  ];
  document.getElementById("state-comparison").innerHTML = states.map(([label, rate, spread, sensitivity]) => `<tr><th>${label}</th><td>${percent.format(rate)}</td><td>${decimal.format(spread)} 円/kWh</td><td>${decimal.format(sensitivity)} 円/kWh</td></tr>`).join("");
  document.getElementById("boundary-rows").innerHTML = value.boundaries.map((point) => `
    <tr><td>${escapeHtml(point.interconnector_code)}</td><td>${escapeHtml(point.boundary_label)}</td><td>${point.boundary_kind === "fence" ? "フェンス" : "連系線"}</td><td>${integer.format(point.analysis_eligible_rows)}</td><td>${integer.format(point.capacity_unavailable_rows)}</td><td>${percent.format(point.mean_planned_utilization)}</td><td>${percent.format(point.congestion_rate)}</td><td>${percent.format(point.price_separation_rate)}</td><td>${decimal.format(point.mean_abs_directional_spread_yen_per_kwh)}</td></tr>
  `).join("");
}

function renderRisk(level) {
  const estimates = data.risk.estimates.filter((item) => item.confidence_level === level);
  const labels = estimates.map((item) => methodNames[item.method]);
  // 長い方式名を残しつつ、スマートフォンでも数値軸の幅を確保する
  const labelMargin = window.matchMedia("(max-width: 620px)").matches ? 112 : 180;
  const layout = {
    ...plotLayout(330),
    barmode: "group",
    margin: { l: labelMargin, r: 20, t: 8, b: 48 },
    xaxis: plotAxis("円", { rangemode: "tozero", tickformat: ",d" }),
    yaxis: plotAxis("", { autorange: "reversed", showgrid: false }),
    legend: { orientation: "h", x: 0, y: 1.12 },
  };
  plotly.newPlot("risk-bars", [
    {
      name: "VaR",
      x: estimates.map((item) => item.var_yen),
      y: labels,
      type: "bar",
      orientation: "h",
      marker: { color: plotColors.primary },
      hovertemplate: "%{y}<br>VaR %{x:,.0f} 円<extra></extra>",
    },
    {
      name: "Expected Shortfall",
      x: estimates.map((item) => item.expected_shortfall_yen),
      y: labels,
      type: "bar",
      orientation: "h",
      marker: { color: plotColors.secondary },
      hovertemplate: "%{y}<br>Expected Shortfall %{x:,.0f} 円<extra></extra>",
    },
  ], layout, plotConfig);
  const historical = estimates.find((item) => item.method === "historical");
  const gaussian = estimates.find((item) => item.method === "variance_covariance");
  const varDifference = Math.round((historical.var_yen / gaussian.var_yen - 1) * 100);
  const esDifference = Math.round((historical.expected_shortfall_yen / gaussian.expected_shortfall_yen - 1) * 100);
  const varDirection = varDifference >= 0 ? "大きく" : "小さく";
  const esDirection = esDifference >= 0 ? "大きく" : "小さく";
  setText("risk-finding", `同じ損失標本でも、分布仮定によって裾リスクの見え方は変わります。ヒストリカル法は分散共分散法より、${Math.round(level * 100)}% VaRを${Math.abs(varDifference)}%${varDirection}、Expected Shortfallを${Math.abs(esDifference)}%${esDirection}見積もりました。単一のVaR水準だけで妥当性を判断せず、未知期間での校正を確認する必要があります。`);
}

function formatPValue(value) {
  return value < 0.001 ? "< 0.001" : decimal.format(value);
}

function renderBacktest() {
  // 固定結果の並びに依存せず、基準から拡張方式への比較順を保つ
  const methods = data.backtest.methods
    .filter((item) => item.confidence_level === 0.99)
    .sort((left, right) => backtestMethodOrder.indexOf(left.method) - backtestMethodOrder.indexOf(right.method));
  document.getElementById("backtest-rows").innerHTML = methods.map((item) => `
    <tr>
      <th>${methodNames[item.method]}</th>
      <td>${integer.format(item.kupiec.exceedances)}</td>
      <td>${percent.format(item.kupiec.observed_rate)}</td>
      <td>${formatPValue(item.kupiec.p_value)}</td>
      <td>${percent.format(item.multi_interval_exceedance_share)}</td>
      <td>${integer.format(item.max_exceedance_episode_length_intervals)}コマ</td>
      <td>${integer.format(item.mean_es_residual_yen)} 円</td>
    </tr>
  `).join("");
  const filtered = methods.find((item) => item.method === "ewma_filtered_historical");
  const transitions = filtered.christoffersen;
  // 遷移確率を重複保存せず、検定に使った遷移数から表示時に導く
  const exceedanceTransitions = transitions.exceedance_to_no_exceedance + transitions.exceedance_to_exceedance;
  const repeatRate = transitions.exceedance_to_exceedance / exceedanceTransitions;
  const finding = findingRules.classifyBacktest(data.backtest.methods, 0.99);
  const rejectionSummary = finding.allFrequencyRejected && finding.allIndependenceRejected
    ? "コマを独立試行とみなす参考p値は全方式で5%未満でした。"
    : "独立試行仮定の参考p値は方式ごとに異なりました。";
  const closestStatement = `${methodNames[finding.closestMethod]}の観測超過率${percent.format(finding.closestObservedRate)}が名目1%に最も近い結果でした。`;
  setText("backtest-finding", `99% VaRでは${rejectionSummary}${closestStatement}EWMA方式で超過後に次も超過した割合は${percent.format(repeatRate)}です。同日48コマで同じ閾値を共有し超過も連続するため、これらのp値を形式的な採否根拠には使いません。`);
  const comparedMethods = new Set(["historical", "season_time_historical", "ewma_filtered_historical"]);
  const selected = data.backtest.conditions.filter((item) => comparedMethods.has(item.method) && item.confidence_level === 0.99 && (
    (item.dimension === "season" && item.group === "spring") ||
    (item.dimension === "time_block" && item.group === "12-18") ||
    item.dimension === "exposure_boundary_congestion"
  ));
  const labels = {
    "season:spring": "春季",
    "time_block:12-18": "12–18時",
    "exposure_boundary_congestion:congested": "東京隣接境界・混雑",
    "exposure_boundary_congestion:uncongested": "東京隣接境界・非混雑",
  };
  const conditionOrder = Object.keys(labels);
  selected.sort((left, right) => {
    const leftCondition = `${left.dimension}:${left.group}`;
    const rightCondition = `${right.dimension}:${right.group}`;
    return conditionOrder.indexOf(leftCondition) - conditionOrder.indexOf(rightCondition)
      || backtestMethodOrder.indexOf(left.method) - backtestMethodOrder.indexOf(right.method);
  });
  document.getElementById("backtest-condition-rows").innerHTML = selected.map((item) => {
    const method = conditionMethodNames[item.method];
    return `<tr><th>${method}・${labels[`${item.dimension}:${item.group}`]}</th><td>${integer.format(item.observations)}</td><td>${integer.format(item.exceedances)}</td><td>${percent.format(item.observed_rate)}</td></tr>`;
  }).join("");
}

function renderFundamentals() {
  const value = data.fundamentals;
  const selected = value.correlations.filter((item) => item.price_measure === "daily_mean" || item.price_measure === "monthly_mean");
  const valid = selected.filter((item) => item.status === "ok");
  const items = [
    ["日次観測", integer.format(value.daily_observations), "日"],
    ["燃料の完全月", integer.format(value.complete_fuel_months), "か月"],
    ["日次要因", integer.format(selected.filter((item) => item.frequency === "daily").length), "系列"],
    ["月次燃料要因", integer.format(selected.filter((item) => item.frequency === "monthly").length), "系列"],
  ];
  document.getElementById("fundamentals-kpis").innerHTML = items.map(([label, number, unit]) => `
    <div><dt>${label}</dt><dd><span class="summary-value">${number}</span><small>${unit}</small></dd></div>
  `).join("");
  document.getElementById("fundamentals-rows").innerHTML = selected.map((item) => `
    <tr><th>${item.frequency === "daily" ? "日次" : "月次"}</th><td>${item.frequency === "daily" ? "日平均" : "月平均"}</td><td>${factorNames[item.factor]}</td><td>${integer.format(item.observation_count)}</td><td>${item.pearson_correlation === null ? "観測不足" : decimal.format(item.pearson_correlation)}</td></tr>
  `).join("");
  const strongest = valid.reduce((left, right) => Math.abs(left.pearson_correlation) >= Math.abs(right.pearson_correlation) ? left : right);
  const comparisons = data.fundamental_value.paired_feature_comparisons.filter((item) => item.candidate_deployable);
  const improved = comparisons.filter((item) => item.inference_result === "improvement_supported").length;
  const degraded = comparisons.filter((item) => item.inference_result === "degradation_supported").length;
  const inconclusive = comparisons.filter((item) => item.inference_result === "inconclusive").length;
  setText("fundamentals-finding", `最も強い同時相関は${factorNames[strongest.factor]}の${decimal.format(strongest.pearson_correlation)}ですが、相関は因果効果や翌日予測力を表しません。相関の強さだけでは予測特徴の採用理由になりません。予測可能な特徴群と3モデルの18比較では、改善を支持した組合せは${integer.format(improved)}件、悪化を支持した組合せは${integer.format(degraded)}件、区別できなかった組合せは${integer.format(inconclusive)}件でした。全遅行実績と派生特徴は3モデルで悪化し、需要・気象の一部は将来の予報入力で再検証する候補として残ります。`);
}

function renderFundamentalValue() {
  const value = data.fundamental_value;
  const modelOrder = ["ridge", "lightgbm", "mlp"];
  const recipeOrder = ["weekly_proxy", "demand", "weather", "generation", "all_raw", "all_derived", "oracle_all"];
  const recipeNames = { weekly_proxy: "前週実績proxy", demand: "需要", weather: "気象", generation: "発電", all_raw: "全遅行実績", all_derived: "全遅行実績＋派生", oracle_all: "同日実績（非運用）" };
  const indexed = new Map(value.paired_feature_comparisons.map((item) => [`${item.candidate_recipe}:${item.model_name}`, item]));
  const changes = recipeOrder.map((recipe) => modelOrder.map((model) => indexed.get(`${recipe}:${model}`).relative_mae_change_percent));
  const hover = recipeOrder.map((recipe) => modelOrder.map((model) => {
    const item = indexed.get(`${recipe}:${model}`);
    const result = item.inference_result === "improvement_supported" ? "改善を支持" : item.inference_result === "degradation_supported" ? "悪化を支持" : "区別できず";
    return `${recipeNames[recipe]} / ${forecastNames[model]}<br>MAE変化率 ${item.relative_mae_change_percent.toFixed(2)}%<br>MAE差 ${item.mean_candidate_minus_reference.toFixed(3)} 円/kWh<br>95%区間 [${item.confidence_lower.toFixed(3)}, ${item.confidence_upper.toFixed(3)}]<br>${result}`;
  }));
  const maximum = Math.max(...changes.flat().map((item) => Math.abs(item)));
  const layout = plotLayout(430);
  layout.margin = { l: 132, r: 44, t: 12, b: 52 };
  layout.xaxis = plotAxis("モデル", { tickmode: "array", tickvals: modelOrder, ticktext: modelOrder.map((item) => forecastNames[item]) });
  layout.yaxis = plotAxis("", { autorange: "reversed", tickmode: "array", tickvals: recipeOrder, ticktext: recipeOrder.map((item) => recipeNames[item]) });
  plotly.newPlot("fundamental-value-chart", [{
    type: "heatmap",
    x: modelOrder,
    y: recipeOrder,
    z: changes,
    text: hover,
    hovertemplate: "%{text}<extra></extra>",
    zmin: -maximum,
    zmax: maximum,
    zmid: 0,
    colorscale: [[0, plotColors.divergingHigh], [0.5, "#f7f7f7"], [1, plotColors.divergingLow]],
    colorbar: { title: { text: "MAE変化率（%）", side: "right" }, thickness: 12 },
  }], layout, plotConfig);
}

function forecastParts(name) {
  if (name.endsWith("_fundamentals")) return [name.replace("_fundamentals", ""), "公開実績lag"];
  if (name.endsWith("_ph")) return [name.replace("_ph", ""), "PH追加"];
  return [name, "市場基準"];
}

function renderForecast() {
  const value = data.forecast;
  const minimumMae = value.metrics.reduce((left, right) => left.mae_yen_per_kwh <= right.mae_yen_per_kwh ? left : right);
  const naive = value.metrics.find((item) => item.model_name === "naive_previous_day");
  const relativeDifference = 1 - minimumMae.mae_yen_per_kwh / naive.mae_yen_per_kwh;
  setText("forecast-statement", `市場履歴には前日同コマ基準を上回る予測信号があり、この固定期間では${forecastNames[forecastParts(minimumMae.model_name)[0]]}がMAEを${percent.format(relativeDifference)}低下させました。一方、モデルの複雑化や公開ファンダメンタルズの追加は一貫した上積みにならず、複雑さ自体を採用理由にはできません。1つの評価期間だけなので一般的なモデル順位とは解釈しません。`);
  setText("forecast-period-note", `固定表は学習${value.training_start}–${value.training_end}、検証${value.validation_start}–${value.validation_end}、評価${value.evaluation_start}–${value.evaluation_end}の単一起点です。単位は円/kWhです。`);
  document.getElementById("forecast-rows").innerHTML = value.metrics.map((item) => {
    const [model, condition] = forecastParts(item.model_name);
    const coverage = item.central_interval_coverage === null ? "—" : percent.format(item.central_interval_coverage);
    const crossing = item.quantile_crossing_rate === null ? "—" : percent.format(item.quantile_crossing_rate);
    return `<tr><th>${forecastNames[model]}</th><td>${condition}</td><td>${decimal.format(item.mae_yen_per_kwh)}</td><td>${decimal.format(item.rmse_yen_per_kwh)}</td><td>${decimal.format(item.spike_mae_yen_per_kwh)}</td><td>${coverage}</td><td>${crossing}</td></tr>`;
  }).join("");
}

function renderRollingForecast() {
  const value = data.rolling_forecast;
  const rows = [...value.model_stability].sort((left, right) => left.mean_rank - right.mean_rank);
  const learnedModels = new Set(["ridge", "lightgbm", "mlp"]);
  const learnedComparisons = value.paired_loss_comparisons.filter((item) => learnedModels.has(item.candidate_model));
  const finding = findingRules.classifyRollingForecast(rows, learnedComparisons);
  const bestCounts = rows
    .filter((item) => learnedModels.has(item.model_name) && item.best_origin_count > 0)
    .map((item) => `${forecastNames[item.model_name]} ${integer.format(item.best_origin_count)}回`)
    .join("、");
  const signalStatement = finding.allImproveBaseline
    ? "3つの学習モデルはいずれも、前日同コマ基準に対する日次MAE差の個別95%区間が0を下回りました。"
    : "学習モデルの改善は評価期間を通じて一貫しませんでした。";
  const winnerStatement = finding.uniqueBestModel === null
    ? `最小MAEは${bestCounts}に分かれ、1方式を一意な最良モデルとは判定できません。`
    : `${forecastNames[finding.uniqueBestModel]}が全評価起点で最小MAEでした。`;
  setText("rolling-forecast-statement", `${signalStatement}${winnerStatement}区間は各モデル対基準の個別比較であり、モデル間の優劣検定ではありません。候補集合と再学習手順を既に見た期間へ適用した探索的な再分析です。`);
  document.getElementById("rolling-forecast-rows").innerHTML = rows.map((item) => `
    <tr><th>${forecastNames[item.model_name]}</th><td>${decimal.format(item.mean_mae_yen_per_kwh)}</td><td>${decimal.format(item.minimum_mae_yen_per_kwh)}–${decimal.format(item.maximum_mae_yen_per_kwh)}</td><td>${decimal.format(item.mean_rank)}</td><td>${integer.format(item.best_origin_count)} / ${integer.format(item.origin_count)}</td></tr>
  `).join("");
}

function rateLabel(row) {
  return `${decimal.format(row.exceedance_rate * 100)}%`;
}

function dailyRiskCell(row) {
  return `<td><span>${row.exceedances}/${row.observations}日</span> <span>${rateLabel(row)}</span></td>`;
}

function renderPathRisk() {
  const value = data.path_risk;
  document.getElementById("path-risk-rows").innerHTML = value.estimates.map((item) => `
    <tr><th>${pathNames[item.model]}</th><td>${Math.round(item.confidence_level * 100)}%</td><td>${integer.format(item.mean_loss_yen)} 円</td><td>${integer.format(item.var_yen)} 円</td><td>${integer.format(item.expected_shortfall_yen)} 円</td></tr>
  `).join("");
  const level = value.estimates.filter((item) => item.confidence_level === 0.95);
  const minimum = level.reduce((left, right) => left.var_yen <= right.var_yen ? left : right);
  const maximum = level.reduce((left, right) => left.var_yen >= right.var_yen ? left : right);
  const rolling95 = value.rolling_backtest.filter((item) => item.confidence_level === 0.95);
  const ou95 = rolling95.find((row) => row.model === "daily_ou");
  setText("daily-risk-rate", rateLabel(ou95));
  setText("daily-risk-period", `${value.evaluation_period.join(" – ")}、各日・各方式${integer.format(value.simulations_per_origin)}本`);
  setText("path-risk-calibration", `${value.calibration_start} – ${value.calibration_end}で推定、各方式${integer.format(value.estimates[0].simulations)}本`);
  document.getElementById("daily-risk-rows").innerHTML = rolling95.map((row) => {
    const row99 = value.rolling_backtest.find((other) => other.model === row.model && other.confidence_level === 0.99);
    return `<tr><th scope="row">${pathNames[row.model]}</th>${dailyRiskCell(row)}${dailyRiskCell(row99)}</tr>`;
  }).join("");
  const finding = findingRules.classifyPathRisk(rolling95, 0.95);
  const bestDistribution = rolling95.reduce((left, right) => left.mean_energy_score_yen_per_kwh <= right.mean_energy_score_yen_per_kwh ? left : right);
  const testStatement = finding.allKupiecRejected
    ? `${rolling95.length}方式すべてで想定確率との一致を棄却しました。`
    : "方式別の検定結果には差がありました。";
  const directionStatement = finding.direction === "broad"
    ? `超過率は最大でも${percent.format(finding.maximumRate)}と名目5%を下回り、分布は実績に対して広い結果でした。`
    : finding.direction === "narrow"
      ? `全方式の超過率が名目5%を上回り、分布は実績に対して狭い結果でした。`
      : "超過率と名目5%の大小は方式によって異なりました。";
  setText("path-risk-finding", `日次OUでコマ間の相関を反映し、旧版と同じ${ou95.observations}日を再評価しました。価格曲線の同時分布を評価するEnergy Scoreが最も小さかったのは${pathNames[bestDistribution.model]}です。ただし、日次OUの95% VaRを超えた日は${ou95.exceedances}日（${rateLabel(ou95)}）で、想定の5%を上回りました。大きな損失の頻度を過小評価しています。5方式を校正済み確率予測としては扱いません。`);
  setText("path-estimate-finding", `固定時点の95% VaRは生成法によって${integer.format(minimum.var_yen)}円から${integer.format(maximum.var_yen)}円まで変わりました。ローリング検証では、${directionStatement}${testStatement}`);
}

// 利用可否は正本文書から抽出された行を表示し、画面側で判断を上書きしない
function renderEligibility() {
  const counts = data.eligibility.reduce((result, item) => ({ ...result, [item.decision]: (result[item.decision] || 0) + 1 }), {});
  document.getElementById("data-summary").innerHTML = Object.entries(counts).map(([decision, count]) => `<span>${escapeHtml(decision)} <strong>${count}</strong></span>`).join("");
  document.getElementById("eligibility-rows").innerHTML = data.eligibility.map((item) => `
    <tr><td>${escapeHtml(item.dataset)}</td><td>${item.category === "market" ? "市場" : "ファンダメンタルズ"}</td><td>${escapeHtml(item.automation)}</td><td>${escapeHtml(item.publication)}</td><td><span class="decision decision-${decisionClasses[item.decision]}">${escapeHtml(item.decision)}</span></td></tr>
  `).join("");
}

document.querySelectorAll("[data-level]").forEach((button) => button.addEventListener("click", () => {
  document.querySelectorAll("[data-level]").forEach((item) => {
    const selected = item === button;
    item.classList.toggle("active", selected);
    item.setAttribute("aria-pressed", String(selected));
  });
  renderRisk(Number(button.dataset.level));
}));

renderMetadata();
renderKpis();
renderMonthlyChart();
renderAreas();
renderFundamentals();
renderFundamentalValue();
renderForecast();
renderRollingForecast();
renderInterconnector();
renderRisk(0.99);
renderBacktest();
renderPathRisk();
renderEligibility();
