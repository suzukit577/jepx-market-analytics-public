"use strict";

const data = window.__DASHBOARD_DATA__;
const integer = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 1 });
const areaNames = { hokkaido: "Hokkaido", tohoku: "Tohoku", tokyo: "Tokyo", chubu: "Chubu", hokuriku: "Hokuriku", kansai: "Kansai", chugoku: "Chugoku", shikoku: "Shikoku", kyushu: "Kyushu" };
const methodNames = { historical: "Historical", ewma_filtered_historical: "EWMA-filtered historical", season_time_historical: "Season and time", variance_covariance: "Variance–covariance", gaussian_monte_carlo: "Gaussian Monte Carlo" };
const backtestMethodOrder = ["historical", "ewma_filtered_historical", "season_time_historical", "variance_covariance", "gaussian_monte_carlo"];
const conditionMethodNames = { historical: "Unconditional", ewma_filtered_historical: "EWMA", season_time_historical: "Season and interval" };
const forecastNames = { ridge: "Ridge", lightgbm: "LightGBM", mlp: "MLP", naive_previous_day: "Previous day", naive_previous_week: "Previous week", naive_seasonal_median: "Weekday median by interval" };
const pathNames = { day_vector_bootstrap: "Multiplicative bootstrap", day_vector_bootstrap_additive: "Additive bootstrap", filtered_day_vector_bootstrap: "EWMA bootstrap", factor_gaussian: "Gaussian factors", daily_ou: "Daily OU" };
const factorNames = { demand: "Demand", temperature: "Temperature", wind_speed: "Wind speed", solar_radiation: "Solar radiation", gas_generation: "Gas", coal_generation: "Coal", oil_generation: "Oil", nuclear_generation: "Nuclear", hydro_generation: "Hydro", wind_generation: "Wind", solar_generation: "Solar PV", coal_import: "Coal import price", crude_oil_import: "Crude oil import price", lng_import: "LNG import price" };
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
    uirevision: "dashboard",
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
  if (title) axis.title = { text: t(title), font: { color: plotColors.muted, size: 11 }, standoff: 8 };
  return axis;
}

function escapeHtml(value) {
  const characters = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(value).replace(/[&<>"']/g, (character) => characters[character]);
}

function setText(id, value) {
  document.getElementById(id).textContent = value;
}

// Keep the published source labels when no translation is available.
const sourceLabels = new Map([
  ["JEPX・OCCTOの公表データ、気象庁ホームページ（https://www.data.jma.go.jp/risk/obsdl/）の観測データ、『貿易統計』（財務省）を加工して作成。貿易統計の取得経路：政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）", "Adapted from data published by JEPX and OCCTO, observations from the Japan Meteorological Agency (https://www.data.jma.go.jp/risk/obsdl/), and Trade Statistics of Japan from the Ministry of Finance, accessed through e-Stat (https://www.e-stat.go.jp/)."],
  ["市場概況と連系線比較は事後分析である。リスクバックテストは過去365日だけで推定するが、事業者固有の損益予測ではない。", "The market and interconnector analyses are retrospective. The risk backtest uses the preceding 365 days for estimation and does not forecast any specific operator’s profit or loss."],
  ["連系線の全体率は境界と30分コマの組を等しく重み付けした記述統計であり、因果効果を示さない。", "The aggregate interconnector rates give equal weight to each boundary and half-hour pair. They cannot establish causality."],
  ["混雑は計画潮流がマージン控除後の利用可能容量の99%以上となる分析上の定義であり、公式な市場分断判定ではない。", "This study defines congestion as scheduled flow of at least 99% of capacity after deducting the margin. This is not an official determination of market splitting."],
  ["VaRとExpected Shortfallは東京エリア1 MWh購入の単位エクスポージャーであり、実在事業者の損益を表さない。", "VaR and expected shortfall assume a 1 MWh purchase in Tokyo. They do not measure any actual operator’s profit or loss."],
  ["需要・気象・発電・燃料との相関は同時点の記述値であり、因果効果または翌日予測力を示さない。", "Contemporaneous correlations with demand, weather, generation and fuel prices do not establish causality or predictive value for the following day."],
  ["翌日価格曲線のv3は、日次OUでコマ間の変動の相関を反映し、同じ368日を再評価した。将来の予測精度は未検証であり、全期間の検定で棄却されなかった方式にも季節別の偏りがある。", "Version 3 models correlated changes across intervals in the daily OU process and reuses the same 368 evaluation days. Future performance remains untested. Seasonal biases persist even for methods the full-period test did not reject."],
  ["北海道・東北間", "Hokkaido–Tohoku"],
  ["東北・東京間", "Tohoku–Tokyo"],
  ["東京・中部間", "Tokyo–Chubu"],
  ["中部・関西間", "Chubu–Kansai"],
  ["中部・北陸間", "Chubu–Hokuriku"],
  ["北陸・関西間", "Hokuriku–Kansai"],
  ["関西・中国間", "Kansai–Chugoku"],
  ["関西・四国間", "Kansai–Shikoku"],
  ["中国・四国間", "Chugoku–Shikoku"],
  ["中国・九州間", "Chugoku–Kyushu"],
  ["北陸フェンス", "Hokuriku fence"],
  ["中部フェンス", "Chubu fence"],
  ["関西フェンス", "Kansai fence"],
  ["JEPX一日前市場", "JEPX day-ahead market"],
  ["採用", "Included"],
  ["公式年度CSVを取得可能", "Official annual CSV files available"],
  ["出所表示を条件に可能", "Allowed with attribution"],
  ["JEPX価格感応度", "JEPX price sensitivity"],
  ["JEPXと同じ条件で可能", "Same conditions as JEPX"],
  ["JEPX入札カーブ", "JEPX bid curves"],
  ["公式日別CSVを低頻度取得", "Infrequent downloads of official daily CSV files"],
  ["JEPX時間前市場", "JEPX intraday market"],
  ["JEPX先渡・間接送電権等", "JEPX forwards, indirect transmission rights and related instruments"],
  ["JEPX HJKS", "JEPX HJKS"],
  ["公開フォームから取得可能", "Available through a public form"],
  ["インバランス料金", "Imbalance charges"],
  ["保留", "On hold"],
  ["公式Web APIと月次CSVあり", "Official web API and monthly CSV files"],
  ["規約に加工結果の公開条件が明示されていない", "Terms do not specify whether processed results may be published"],
  ["需給調整市場", "Balancing market"],
  ["自動的大量取得には事前承諾が必要", "Automated bulk downloads require prior consent"],
  ["非商用は出典・加工表示を条件に可能", "Noncommercial use with attribution and notice of modifications"],
  ["電力先物", "Electricity futures"],
  ["対象外", "Excluded"],
  ["無償の再現可能な履歴取得経路なし", "No free, reproducible way to retrieve historical data"],
  ["契約条件の確認が必要", "Check the contract terms"],
  ["OCCTO連系線潮流実績・運用容量", "OCCTO interconnector flows and operating capacity"],
  ["公式一括画面から月次取得", "Monthly downloads from the official bulk download page"],
  ["出典と加工表示を条件に可能", "Allowed with attribution and notice of modifications"],
  ["OCCTOエリア需要実績", "OCCTO actual area demand"],
  ["OCCTOユニット別発電実績", "OCCTO actual generation by unit"],
  ["公式検索・CSV出力を月次で低頻度利用", "Infrequent monthly use of official search and CSV export"],
  ["OCCTO需給見通し・広域予備率", "OCCTO supply and demand outlook and cross-regional reserve margin"],
  ["公式一括画面から期間別または現在断面を取得", "Period or current snapshot from the official bulk download page"],
  ["OCCTO地内基幹線・系統作業・故障・出力抑制・容量計画", "OCCTO regional trunk lines, outages, faults, curtailment and capacity plans"],
  ["公式一括画面から低頻度取得", "Infrequent downloads from the official bulk download page"],
  ["気象庁観測値", "JMA observations"],
  ["10代表官署を年単位取得", "Annual downloads for ten representative stations"],
  ["公共データ利用規約に基づき可能", "Allowed under the Public Data License"],
  ["気象庁府県天気予報", "JMA prefectural forecasts"],
  ["10代表区域の公式JSONを低頻度取得", "Infrequent retrieval of official JSON for ten representative regions"],
  ["資源エネルギー庁統計", "Agency for Natural Resources and Energy statistics"],
  ["条件付き", "Conditional"],
  ["配布ファイル単位で確認する", "Check each file"],
  ["原則として公共データ利用規約に基づき可能", "Generally allowed under the Public Data License"],
  ["資源エネルギー庁 発電用LNG在庫", "Agency for Natural Resources and Energy LNG stocks for power generation"],
  ["公式画面が自動取得を拒否するため未自動化", "Manual only. The official site blocks automation."],
  ["公共データ利用規約と個別資料を確認", "Check the Public Data License and each document"],
  ["財務省貿易統計", "Ministry of Finance trade statistics"],
  ["e-Statの公式年次CSVを低頻度取得", "Infrequent downloads of official annual CSV files from e-Stat"],
  ["日本銀行為替統計", "Bank of Japan exchange rates"],
  ["公式の時系列データあり", "Official time series available"],
  ["無断改変禁止と加工分析の関係が不明確", "It is unclear how the ban on unauthorized changes applies to analysis"],
  ["一般送配電事業者の公開値", "Public figures from transmission and distribution operators"],
  ["個別審査", "Case-by-case review"],
  ["事業者ごとに異なる", "Varies by operator"],
  ["各社の条件が異なる", "Each operator has its own terms"],
  ["東京エリア需給", "Tokyo area supply and demand"],
  ["東京電力PGの月次ZIPを取得可能", "Monthly ZIP files available from TEPCO Power Grid"],
  ["私的利用を超える利用に事前承諾を要する", "Use beyond private purposes requires prior consent"],
]);

function sourceLabel(value) {
  return isJapanese() ? value : sourceLabels.get(value) ?? value;
}

function renderMetadata() {
  setText("period", `${data.period.start} – ${data.period.end}`);
  setText("interconnector-period", `${data.interconnector.period.start} – ${data.interconnector.period.end}`);
  setText("providers", data.providers.join(" / "));
  setText("executed-on", data.executed_on);
  setText("attribution", (isJapanese()
    ? `出典　${sourceLabel(data.attribution)}`
    : `Source: ${sourceLabel(data.attribution)}`));
  document.getElementById("limitations").innerHTML = data.limitations.map((item) => `<li>${escapeHtml(sourceLabel(item))}</li>`).join("");
}

function renderKpis() {
  const market = data.market;
  const items = [
    [t("Mean system price"), decimal.format(market.mean_system_price_yen_per_kwh), t("JPY/kWh")],
    [t("Peak system price"), decimal.format(market.max_system_price_yen_per_kwh), t("JPY/kWh")],
    [t("Mean matched volume"), integer.format(market.mean_matched_mwh), t("MWh / interval")],
    [t("Area price divergence"), percent.format(market.any_area_basis_rate), (isJapanese()
    ? `${integer.format(market.intervals)}コマ`
    : `${integer.format(market.intervals)} intervals`)],
  ];
  document.getElementById("market-kpis").innerHTML = items.map(([label, value, unit]) => `
    <div><dt>${label}</dt><dd><span class="summary-value">${value}</span> <small>${unit}</small></dd></div>
  `).join("");
  setText("market-statement", (isJapanese()
    ? `全コマの${percent.format(market.any_area_basis_rate)}で、少なくとも1エリアの価格がシステムプライスと異なった。システムプライスだけではこの地域差を捉えられない。この指標は公式の市場分断率や連系線の混雑率とは異なる。`
    : `At least one area price differed from the system price in ${percent.format(market.any_area_basis_rate)} of intervals. The system price alone misses this regional variation. This measure is neither an official market-splitting rate nor an interconnector congestion rate.`));
}

// Render the published data without contacting providers or analysis APIs.
function renderMonthlyChart() {
  const points = data.market.monthly;
  const layout = {
    ...plotLayout(290),
    showlegend: false,
    hovermode: "x unified",
    xaxis: plotAxis("", { type: "date", showgrid: false, tickformat: "%Y-%m" }),
    yaxis: plotAxis("JPY/kWh"),
  };
  plotly.react("monthly-chart", [{
    x: points.map((point) => point.month),
    y: points.map((point) => point.mean_system_price_yen_per_kwh),
    type: "scatter",
    mode: "lines",
    line: { color: plotColors.primary, width: plotLineWidths.data },
    hovertemplate: t("%{x|%Y-%m}<br>%{y:.2f} JPY/kWh<extra></extra>"),
  }], layout, plotConfig);
}

function renderAreas() {
  const points = [...data.market.areas].sort((left, right) => right.mean_absolute_basis_yen_per_kwh - left.mean_absolute_basis_yen_per_kwh);
  const layout = {
    ...plotLayout(360),
    margin: { l: 58, r: 18, t: 8, b: 42 },
    showlegend: false,
    xaxis: plotAxis("JPY/kWh", { rangemode: "tozero" }),
    yaxis: plotAxis("", { autorange: "reversed", showgrid: false }),
  };
  plotly.react("area-bars", [{
    x: points.map((point) => point.mean_absolute_basis_yen_per_kwh),
    y: points.map((point) => t(areaNames[point.area])),
    type: "bar",
    orientation: "h",
    marker: { color: plotColors.primary },
    hovertemplate: t("%{y}<br>%{x:.2f} JPY/kWh<extra></extra>"),
  }], layout, plotConfig);
}

function renderInterconnector() {
  const value = data.interconnector;
  setText("structure-statement", (isJapanese()
    ? `容量を確認できた行で比較すると、混雑時（${percent.format(value.congested_price_separation_rate)}）の方が非混雑時（${percent.format(value.uncongested_price_separation_rate)}）よりも価格が異なる割合が高かった。同時点の観測だけでは、混雑が価格差を生んだかどうかはわからない。`
    : `Where capacity was known, prices separated more often under congestion (${percent.format(value.congested_price_separation_rate)}) than outside it (${percent.format(value.uncongested_price_separation_rate)}). These simultaneous observations cannot establish whether congestion caused the price differences.`));
  setText("structure-note", (isJapanese()
    ? `対象${integer.format(value.analysis_eligible_rows)}行のうち、混雑の有無を判定できたのは${integer.format(value.congestion_classified_rows)}行。容量がゼロの${integer.format(value.capacity_unavailable_rows)}行を混雑の比較から除外した。境界の片側にある複数エリアで価格が異なる${integer.format(value.ambiguous_boundary_price_rows)}行では、境界価格も使わなかった。`
    : `${integer.format(value.analysis_eligible_rows)} eligible rows, of which ${integer.format(value.congestion_classified_rows)} could be classified. We excluded ${integer.format(value.capacity_unavailable_rows)} zero-capacity rows from the congestion comparison. We also omitted boundary prices for ${integer.format(value.ambiguous_boundary_price_rows)} rows where prices differed within the group of areas on one side.`));
  const states = [
    [t("Congested"), value.congested_price_separation_rate, value.mean_abs_spread_when_congested_yen_per_kwh, value.mean_sensitivity_when_congested_yen_per_kwh],
    [t("Uncongested"), value.uncongested_price_separation_rate, value.mean_abs_spread_when_uncongested_yen_per_kwh, value.mean_sensitivity_when_uncongested_yen_per_kwh],
  ];
  document.getElementById("state-comparison").innerHTML = states.map(([label, rate, spread, sensitivity]) => `<tr><th>${label}</th><td>${percent.format(rate)}</td><td>${decimal.format(spread)} ${t("JPY/kWh")}</td><td>${decimal.format(sensitivity)} ${t("JPY/kWh")}</td></tr>`).join("");
  document.getElementById("boundary-rows").innerHTML = value.boundaries.map((point) => `
    <tr><td>${escapeHtml(point.interconnector_code)}</td><td>${escapeHtml(sourceLabel(point.boundary_label))}</td><td>${point.boundary_kind === "fence" ? t("Fence") : t("Interconnector")}</td><td>${integer.format(point.analysis_eligible_rows)}</td><td>${integer.format(point.capacity_unavailable_rows)}</td><td>${percent.format(point.mean_planned_utilization)}</td><td>${percent.format(point.congestion_rate)}</td><td>${percent.format(point.price_separation_rate)}</td><td>${decimal.format(point.mean_abs_directional_spread_yen_per_kwh)}</td></tr>
  `).join("");
}

function renderRisk(level) {
  const estimates = data.risk.estimates.filter((item) => item.confidence_level === level);
  const labels = estimates.map((item) => t(methodNames[item.method]));
  // Leave room for the numeric axis and long method names on phones.
  const labelMargin = window.matchMedia("(max-width: 620px)").matches ? 112 : 180;
  const layout = {
    ...plotLayout(330),
    barmode: "group",
    margin: { l: labelMargin, r: 20, t: 8, b: 48 },
    xaxis: plotAxis("JPY", { rangemode: "tozero", tickformat: ",d" }),
    yaxis: plotAxis("", { autorange: "reversed", showgrid: false }),
    legend: { orientation: "h", x: 0, y: 1.12 },
  };
  plotly.react("risk-bars", [
    {
      name: "VaR",
      x: estimates.map((item) => item.var_yen),
      y: labels,
      type: "bar",
      orientation: "h",
      marker: { color: plotColors.primary },
      hovertemplate: t("%{y}<br>VaR %{x:,.0f} JPY<extra></extra>"),
    },
    {
      name: t("Expected Shortfall"),
      x: estimates.map((item) => item.expected_shortfall_yen),
      y: labels,
      type: "bar",
      orientation: "h",
      marker: { color: plotColors.secondary },
      hovertemplate: t("%{y}<br>Expected shortfall %{x:,.0f} JPY<extra></extra>"),
    },
  ], layout, plotConfig);
  const historical = estimates.find((item) => item.method === "historical");
  const gaussian = estimates.find((item) => item.method === "variance_covariance");
  const varDifference = Math.round((historical.var_yen / gaussian.var_yen - 1) * 100);
  const esDifference = Math.round((historical.expected_shortfall_yen / gaussian.expected_shortfall_yen - 1) * 100);
  const varDirection = varDifference >= 0 ? t(" higher") : t(" lower");
  const esDirection = esDifference >= 0 ? t(" higher") : t(" lower");
  setText("risk-finding", (isJapanese()
    ? `同じ損失でも、仮定によって分布の裾の推定値が変わる。ヒストリカル法は分散共分散法に比べ、${Math.round(level * 100)}% VaRが${Math.abs(varDifference)}%${varDirection}。期待ショートフォールは${Math.abs(esDifference)}%${esDirection}。未使用の期間で複数のしきい値を使い、推定が実態に合うかを確かめる必要がある。`
    : `The same losses give different tail estimates under different assumptions. Relative to the variance–covariance method, the historical estimate of ${Math.round(level * 100)}% VaR was ${Math.abs(varDifference)}%${varDirection} and expected shortfall was ${Math.abs(esDifference)}%${esDirection}. Calibration needs testing on unseen periods at more than one threshold.`));
}

function formatPValue(value) {
  return value < 0.001 ? "< 0.001" : decimal.format(value);
}

function renderBacktest() {
  // Order the methods independently of the input rows.
  const methods = data.backtest.methods
    .filter((item) => item.confidence_level === 0.99)
    .sort((left, right) => backtestMethodOrder.indexOf(left.method) - backtestMethodOrder.indexOf(right.method));
  document.getElementById("backtest-rows").innerHTML = methods.map((item) => `
    <tr>
      <th>${t(methodNames[item.method])}</th>
      <td>${integer.format(item.kupiec.exceedances)}</td>
      <td>${percent.format(item.kupiec.observed_rate)}</td>
      <td>${formatPValue(item.kupiec.p_value)}</td>
      <td>${percent.format(item.multi_interval_exceedance_share)}</td>
      <td>${integer.format(item.max_exceedance_episode_length_intervals)} ${t("intervals")}</td>
      <td>${integer.format(item.mean_es_residual_yen)} ${t("JPY")}</td>
    </tr>
  `).join("");
  const filtered = methods.find((item) => item.method === "ewma_filtered_historical");
  const transitions = filtered.christoffersen;
  // Use the transition counts from the independence test.
  const exceedanceTransitions = transitions.exceedance_to_no_exceedance + transitions.exceedance_to_exceedance;
  const repeatRate = transitions.exceedance_to_exceedance / exceedanceTransitions;
  const finding = findingRules.classifyBacktest(data.backtest.methods, 0.99);
  const rejectionSummary = finding.allFrequencyRejected && finding.allIndependenceRejected
    ? t("Assuming independent intervals, all methods gave p-values below 5%. ")
    : t("The reference p-values under the independence assumption varied by method. ");
  const closestStatement = (isJapanese()
    ? `想定の1%に最も近かったのは${t(methodNames[finding.closestMethod])}で、観測超過率は${percent.format(finding.closestObservedRate)}だった。`
    : `${t(methodNames[finding.closestMethod])} came closest to the nominal 1% with an observed exceedance rate of ${percent.format(finding.closestObservedRate)}. `);
  setText("backtest-finding", (isJapanese()
    ? `99% VaRの結果を見る。${rejectionSummary}${closestStatement}EWMAでは、超過の直後のコマも超過した割合は${percent.format(repeatRate)}に達した。1日48コマが同じしきい値を共有し、超過も集中するため、このp値でモデルの採否は決められない。`
    : `99% VaR. ${rejectionSummary}${closestStatement}With EWMA, the interval following an exceedance also exceeded the threshold ${percent.format(repeatRate)} of the time. Each day shares one threshold across 48 intervals and exceedances cluster, so these p-values cannot settle model selection.`));
  const comparedMethods = new Set(["historical", "season_time_historical", "ewma_filtered_historical"]);
  const selected = data.backtest.conditions.filter((item) => comparedMethods.has(item.method) && item.confidence_level === 0.99 && (
    (item.dimension === "season" && item.group === "spring") ||
    (item.dimension === "time_block" && item.group === "12-18") ||
    item.dimension === "exposure_boundary_congestion"
  ));
  const labels = {
    "season:spring": t("Spring"),
    "time_block:12-18": "12:00–18:00",
    "exposure_boundary_congestion:congested": t("Tokyo boundary, congested"),
    "exposure_boundary_congestion:uncongested": t("Tokyo boundary, uncongested"),
  };
  const conditionOrder = Object.keys(labels);
  selected.sort((left, right) => {
    const leftCondition = `${left.dimension}:${left.group}`;
    const rightCondition = `${right.dimension}:${right.group}`;
    return conditionOrder.indexOf(leftCondition) - conditionOrder.indexOf(rightCondition)
      || backtestMethodOrder.indexOf(left.method) - backtestMethodOrder.indexOf(right.method);
  });
  document.getElementById("backtest-condition-rows").innerHTML = selected.map((item) => {
    const method = t(conditionMethodNames[item.method]);
    return `<tr><th>${method} · ${labels[`${item.dimension}:${item.group}`]}</th><td>${integer.format(item.observations)}</td><td>${integer.format(item.exceedances)}</td><td>${percent.format(item.observed_rate)}</td></tr>`;
  }).join("");
}

function renderFundamentals() {
  const value = data.fundamentals;
  const selected = value.correlations.filter((item) => item.price_measure === "daily_mean" || item.price_measure === "monthly_mean");
  const valid = selected.filter((item) => item.status === "ok");
  const items = [
    [t("Daily observations"), integer.format(value.daily_observations), t(" days")],
    [t("Complete fuel months"), integer.format(value.complete_fuel_months), t(" months")],
    [t("Daily factors"), integer.format(selected.filter((item) => item.frequency === "daily").length), t(" series")],
    [t("Monthly fuel factors"), integer.format(selected.filter((item) => item.frequency === "monthly").length), t(" series")],
  ];
  document.getElementById("fundamentals-kpis").innerHTML = items.map(([label, number, unit]) => `
    <div><dt>${label}</dt><dd><span class="summary-value">${number}</span> <small>${unit}</small></dd></div>
  `).join("");
  document.getElementById("fundamentals-rows").innerHTML = selected.map((item) => `
    <tr><th>${item.frequency === "daily" ? t("Daily") : t("Monthly")}</th><td>${item.frequency === "daily" ? t("Daily mean") : t("Monthly mean")}</td><td>${t(factorNames[item.factor])}</td><td>${integer.format(item.observation_count)}</td><td>${item.pearson_correlation === null ? t("Too few observations") : decimal.format(item.pearson_correlation)}</td></tr>
  `).join("");
  const strongest = valid.reduce((left, right) => Math.abs(left.pearson_correlation) >= Math.abs(right.pearson_correlation) ? left : right);
  const comparisons = data.fundamental_value.paired_feature_comparisons.filter((item) => item.candidate_deployable);
  const improved = comparisons.filter((item) => item.inference_result === "improvement_supported").length;
  const degraded = comparisons.filter((item) => item.inference_result === "degradation_supported").length;
  const inconclusive = comparisons.filter((item) => item.inference_result === "inconclusive").length;
  setText("fundamentals-finding", (isJapanese()
    ? `同時点で最も強い相関を示したのは${t(factorNames[strongest.factor])}で、相関係数は${decimal.format(strongest.pearson_correlation)}だった。相関だけでは因果関係や翌日の予測への有用性は判断できない。対象の特徴量と3モデルを組み合わせた18通りの比較で、改善を支持したのは${integer.format(improved)}件、悪化を支持したのは${integer.format(degraded)}件、結論が出なかったのは${integer.format(inconclusive)}件。過去の観測値と派生変数をすべて追加すると、3モデルとも悪化した。需要と気象の一部については、受渡し前に入手できる予報を使って再検証する余地がある。`
    : `The strongest contemporaneous correlation was for ${t(factorNames[strongest.factor])} at ${decimal.format(strongest.pearson_correlation)}. Correlation alone establishes neither causality nor next-day predictive value. Across 18 comparisons of eligible feature sets and three models, ${integer.format(improved)} supported an improvement, ${integer.format(degraded)} supported a deterioration and ${integer.format(inconclusive)} were inconclusive. Adding all lagged observations and derived features hurt all three models. Some demand and weather inputs warrant another test using forecasts available before delivery.`));
}

function renderFundamentalValue() {
  const value = data.fundamental_value;
  const modelOrder = ["ridge", "lightgbm", "mlp"];
  const recipeOrder = ["weekly_proxy", "demand", "weather", "generation", "all_raw", "all_derived", "oracle_all"];
  const recipeNames = { weekly_proxy: t("Prior week proxy"), demand: t("Demand"), weather: t("Weather"), generation: t("Generation"), all_raw: t("All lagged values"), all_derived: t("Lagged + derived"), oracle_all: t("Same day (diagnostic)") };
  const indexed = new Map(value.paired_feature_comparisons.map((item) => [`${item.candidate_recipe}:${item.model_name}`, item]));
  const changes = recipeOrder.map((recipe) => modelOrder.map((model) => indexed.get(`${recipe}:${model}`).relative_mae_change_percent));
  const hover = recipeOrder.map((recipe) => modelOrder.map((model) => {
    const item = indexed.get(`${recipe}:${model}`);
    const result = item.inference_result === "improvement_supported" ? t("Improvement") : item.inference_result === "degradation_supported" ? t("Deterioration") : t("Inconclusive");
    return (isJapanese()
    ? `${recipeNames[recipe]} / ${t(forecastNames[model])}<br>MAE変化率 ${item.relative_mae_change_percent.toFixed(2)}%<br>MAEの差 ${item.mean_candidate_minus_reference.toFixed(3)} 円/kWh<br>95%区間 [${item.confidence_lower.toFixed(3)}, ${item.confidence_upper.toFixed(3)}]<br>${result}`
    : `${recipeNames[recipe]} / ${t(forecastNames[model])}<br>MAE change  ${item.relative_mae_change_percent.toFixed(2)}%<br>MAE difference  ${item.mean_candidate_minus_reference.toFixed(3)}  JPY/kWh<br>95% interval [${item.confidence_lower.toFixed(3)}, ${item.confidence_upper.toFixed(3)}]<br>${result}`);
  }));
  const maximum = Math.max(...changes.flat().map((item) => Math.abs(item)));
  const layout = plotLayout(430);
  layout.margin = { l: 132, r: 44, t: 12, b: 52 };
  layout.xaxis = plotAxis("Model", { tickmode: "array", tickvals: modelOrder, ticktext: modelOrder.map((item) => forecastNames[item]) });
  layout.yaxis = plotAxis("", { autorange: "reversed", tickmode: "array", tickvals: recipeOrder, ticktext: recipeOrder.map((item) => recipeNames[item]) });
  plotly.react("fundamental-value-chart", [{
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
    colorbar: { title: { text: t("MAE change (%)"), side: "right" }, thickness: 12 },
  }], layout, plotConfig);
}

function forecastParts(name) {
  if (name.endsWith("_fundamentals")) return [name.replace("_fundamentals", ""), t("Lagged public data")];
  if (name.endsWith("_ph")) return [name.replace("_ph", ""), t("With PH")];
  return [name, t("Market history")];
}

function renderForecast() {
  const value = data.forecast;
  const minimumMae = value.metrics.reduce((left, right) => left.mae_yen_per_kwh <= right.mae_yen_per_kwh ? left : right);
  const naive = value.metrics.find((item) => item.model_name === "naive_previous_day");
  const relativeDifference = 1 - minimumMae.mae_yen_per_kwh / naive.mae_yen_per_kwh;
  setText("forecast-statement", (isJapanese()
    ? `今回の分割では、${t(forecastNames[forecastParts(minimumMae.model_name)[0]])}の平均絶対誤差（MAE）は前日同時刻の価格を使った場合より${percent.format(relativeDifference)}小さかった。複雑なモデルや公表データを追加した方法が、一貫して単純な方法を上回ったわけではない。1回の評価期間では一般的な順位は決められない。`
    : `On this fixed split, ${t(forecastNames[forecastParts(minimumMae.model_name)[0]])} reduced mean absolute error (MAE) by ${percent.format(relativeDifference)} relative to the same interval on the previous day. More complex models and extra public data did not consistently improve on simpler choices. One evaluation period cannot establish a general ranking.`));
  setText("forecast-period-note", (isJapanese()
    ? `予測の起点は1時点。学習期間は${value.training_start}～${value.training_end}、検証期間は${value.validation_start}～${value.validation_end}、評価期間は${value.evaluation_start}～${value.evaluation_end}。価格の単位は円/kWh。`
    : `Single forecast origin. Training ${value.training_start}–${value.training_end}, validation ${value.validation_start}–${value.validation_end}, evaluation ${value.evaluation_start}–${value.evaluation_end}. Prices are in JPY/kWh.`));
  document.getElementById("forecast-rows").innerHTML = value.metrics.map((item) => {
    const [model, condition] = forecastParts(item.model_name);
    const coverage = item.central_interval_coverage === null ? "—" : percent.format(item.central_interval_coverage);
    const crossing = item.quantile_crossing_rate === null ? "—" : percent.format(item.quantile_crossing_rate);
    return `<tr><th>${t(forecastNames[model])}</th><td>${condition}</td><td>${decimal.format(item.mae_yen_per_kwh)}</td><td>${decimal.format(item.rmse_yen_per_kwh)}</td><td>${decimal.format(item.spike_mae_yen_per_kwh)}</td><td>${coverage}</td><td>${crossing}</td></tr>`;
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
    .map((item) => `${t(forecastNames[item.model_name])} (${integer.format(item.best_origin_count)})`)
    .join(", ");
  const signalStatement = finding.allImproveBaseline
    ? t("For each of the three fitted models, the individual 95% interval for the daily MAE difference from the previous-day baseline lay below zero. ")
    : t("Improvements varied across evaluation periods. ");
  const winnerStatement = finding.uniqueBestModel === null
    ? (isJapanese()
    ? `モデル別にMAEが最小になった期間の数は${bestCounts}。すべての起点で最小になったモデルはなかった。`
    : `Number of periods with the lowest MAE by model: ${bestCounts}. No single model won across all origins. `)
    : (isJapanese()
    ? `すべての起点で${t(forecastNames[finding.uniqueBestModel])}のMAEが最小になった。`
    : `${t(forecastNames[finding.uniqueBestModel])} had the lowest MAE at every origin. `);
  setText("rolling-forecast-statement", (isJapanese()
    ? `${signalStatement}${winnerStatement}各区間が示すのは各モデルと基準との差で、学習したモデル同士の順位は決められない。この探索的な再分析では、候補と再学習方法を選ぶ際にすでに調べた期間を使用した。`
    : `${signalStatement}${winnerStatement}Each interval compares one model with the baseline. It cannot rank the fitted models against each other. This exploratory reanalysis uses a period already examined when choosing candidates and retraining procedures.`));
  document.getElementById("rolling-forecast-rows").innerHTML = rows.map((item) => `
    <tr><th>${t(forecastNames[item.model_name])}</th><td>${decimal.format(item.mean_mae_yen_per_kwh)}</td><td>${decimal.format(item.minimum_mae_yen_per_kwh)}–${decimal.format(item.maximum_mae_yen_per_kwh)}</td><td>${decimal.format(item.mean_rank)}</td><td>${integer.format(item.best_origin_count)} / ${integer.format(item.origin_count)}</td></tr>
  `).join("");
}

function rateLabel(row) {
  return `${decimal.format(row.exceedance_rate * 100)}%`;
}

function dailyRiskCell(row) {
  return (isJapanese()
    ? `<td><span>${row.exceedances}/${row.observations}日</span> <span>${rateLabel(row)}</span></td>`
    : `<td><span>${row.exceedances}/${row.observations} days</span> <span>${rateLabel(row)}</span></td>`);
}

function renderPathRisk() {
  const value = data.path_risk;
  document.getElementById("path-risk-rows").innerHTML = value.estimates.map((item) => `
    <tr><th>${t(pathNames[item.model])}</th><td>${Math.round(item.confidence_level * 100)}%</td><td>${integer.format(item.mean_loss_yen)} ${t("JPY")}</td><td>${integer.format(item.var_yen)} ${t("JPY")}</td><td>${integer.format(item.expected_shortfall_yen)} ${t("JPY")}</td></tr>
  `).join("");
  const level = value.estimates.filter((item) => item.confidence_level === 0.95);
  const minimum = level.reduce((left, right) => left.var_yen <= right.var_yen ? left : right);
  const maximum = level.reduce((left, right) => left.var_yen >= right.var_yen ? left : right);
  const rolling95 = value.rolling_backtest.filter((item) => item.confidence_level === 0.95);
  const ou95 = rolling95.find((row) => row.model === "daily_ou");
  setText("daily-risk-rate", rateLabel(ou95));
  setText("daily-risk-period", (isJapanese()
    ? `${value.evaluation_period.join(" – ")}。1日当たり各手法で${integer.format(value.simulations_per_origin)}回シミュレーション`
    : `${value.evaluation_period.join(" – ")}, simulations per day and method: ${integer.format(value.simulations_per_origin)} simulations`));
  setText("path-risk-calibration", (isJapanese()
    ? `${value.calibration_start}～${value.calibration_end}。各手法で${integer.format(value.estimates[0].simulations)}回シミュレーション`
    : `${value.calibration_start} – ${value.calibration_end}, ${integer.format(value.estimates[0].simulations)} simulations per method`));
  document.getElementById("daily-risk-rows").innerHTML = rolling95.map((row) => {
    const row99 = value.rolling_backtest.find((other) => other.model === row.model && other.confidence_level === 0.99);
    return `<tr><th scope="row">${t(pathNames[row.model])}</th>${dailyRiskCell(row)}${dailyRiskCell(row99)}</tr>`;
  }).join("");
  const finding = findingRules.classifyPathRisk(rolling95, 0.95);
  const bestDistribution = rolling95.reduce((left, right) => left.mean_energy_score_yen_per_kwh <= right.mean_energy_score_yen_per_kwh ? left : right);
  const testStatement = finding.allKupiecRejected
    ? (isJapanese()
    ? `${rolling95.length}手法で、超過確率が想定値に等しいという仮説を棄却した。`
    : `${rolling95.length} methods rejected the nominal exceedance probability.`)
    : t("Test results differed across methods.");
  const directionStatement = finding.direction === "broad"
    ? (isJapanese()
    ? `観測超過率は最大でも${percent.format(finding.maximumRate)}と想定の5%を下回った。観測損失に比べてシミュレーションの分布が広すぎた。`
    : `The highest observed exceedance rate was ${percent.format(finding.maximumRate)}, below the nominal 5%. The simulated distributions were too wide for the observed losses.`)
    : finding.direction === "narrow"
      ? (isJapanese()
    ? `すべての超過率が想定の5%を上回った。観測損失に比べてシミュレーションの分布が狭すぎた。`
    : `All rates exceeded the nominal 5%. The simulated distributions were too narrow for the observed losses.`)
      : t("Some exceedance rates were above the nominal 5% and others below.");
  setText("path-risk-finding", (isJapanese()
    ? `日次OUにコマ間の相関を取り入れ、前回と同じ${ou95.observations}日間を再評価した。価格曲線の同時分布のエネルギースコアが最も良かったのは${t(pathNames[bestDistribution.model])}。日次損失が日次OUの95% VaRを超えたのは${ou95.exceedances}日（${rateLabel(ou95)}）で、想定の5%を上回った。このモデルは大きな損失の頻度を過小評価した。5手法のいずれも超過率が想定に合っているとはみなせない。`
    : `We included cross-interval correlations in daily OU and re-evaluated the same ${ou95.observations} days as before. The best energy score for the joint distribution of the price curve came from ${t(pathNames[bestDistribution.model])}. Daily losses exceeded the daily OU 95% VaR on ${ou95.exceedances} days (${rateLabel(ou95)}), above the expected 5%. The model underestimated how often large losses occurred. None of the five methods should be treated as calibrated.`));
  setText("path-estimate-finding", (isJapanese()
    ? `予測の起点を固定すると、手法別の95% VaRは${integer.format(minimum.var_yen)}円から${integer.format(maximum.var_yen)}円までの幅があった。${directionStatement}${testStatement}`
    : `At a fixed origin, the 95% VaR ranged from JPY ${integer.format(minimum.var_yen)} to JPY ${integer.format(maximum.var_yen)} across methods. ${directionStatement} ${testStatement}`));
}

// Use each eligibility decision as recorded when the dashboard was built.
function renderEligibility() {
  const counts = data.eligibility.reduce((result, item) => ({ ...result, [item.decision]: (result[item.decision] || 0) + 1 }), {});
  document.getElementById("data-summary").innerHTML = Object.entries(counts).map(([decision, count]) => `<span>${escapeHtml(sourceLabel(decision))} <strong>${count}</strong></span>`).join("");
  document.getElementById("eligibility-rows").innerHTML = data.eligibility.map((item) => `
    <tr><td>${escapeHtml(sourceLabel(item.dataset))}</td><td>${item.category === "market" ? t("Market") : t("Fundamentals")}</td><td>${escapeHtml(sourceLabel(item.automation))}</td><td>${escapeHtml(sourceLabel(item.publication))}</td><td><span class="decision decision-${decisionClasses[item.decision]}">${escapeHtml(sourceLabel(item.decision))}</span></td></tr>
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

function renderDashboard() {
  renderMetadata();
  renderKpis();
  renderMonthlyChart();
  renderAreas();
  renderFundamentals();
  renderFundamentalValue();
  renderForecast();
  renderRollingForecast();
  renderInterconnector();
  renderRisk(Number(document.querySelector('[data-level][aria-pressed="true"]').dataset.level));
  renderBacktest();
  renderPathRisk();
  renderEligibility();
}

renderDashboard();
