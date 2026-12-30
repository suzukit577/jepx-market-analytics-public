"use strict";

// Compare the nine areas separately from the detailed Tokyo estimates.
const areaComparison = data.area_comparison;
const areaOrder = areaComparison.areas;
const forecastOrder = [
  "naive_previous_day",
  "naive_previous_week",
  "naive_seasonal_median",
  "ridge",
  "lightgbm",
  "mlp",
];

function areaForecasts(area) {
  return areaComparison.forecast_metrics
    .filter((item) => item.area === area)
    .sort(
      (left, right) =>
        forecastOrder.indexOf(left.model_name) -
        forecastOrder.indexOf(right.model_name),
    );
}

function renderAreaOverview() {
  const comparisonModels = forecastOrder.filter(
    (model) => model !== "naive_previous_day",
  );
  const improvementMatrix = areaOrder.map((area) => {
    const metrics = areaForecasts(area);
    const reference = metrics.find(
      (item) => item.model_name === "naive_previous_day",
    );
    const metricByModel = Object.fromEntries(
      metrics.map((item) => [item.model_name, item]),
    );
    return comparisonModels.map(
      (model) =>
        100 *
        (1 -
          metricByModel[model].mae_yen_per_kwh /
            reference.mae_yen_per_kwh),
    );
  });
  const labels = areaOrder.map((area) => t(areaNames[area]));
  const colorLimit = Math.max(
    1,
    ...improvementMatrix.flat().map((value) => Math.abs(value)),
  );
  const improvementLabels = improvementMatrix.map((row) =>
    row.map((value) => (value >= 0 ? "+" : "") + value.toFixed(1) + "%"),
  );
  const layout = {
    ...plotLayout(470),
    margin: { l: 68, r: 92, t: 8, b: 78 },
    xaxis: plotAxis("", { tickangle: -18, fixedrange: true, showgrid: false }),
    yaxis: plotAxis("", { autorange: "reversed", fixedrange: true, showgrid: false }),
    annotations: improvementMatrix.flatMap((row, rowIndex) =>
      row.map((value, columnIndex) => ({
        x: t(forecastNames[comparisonModels[columnIndex]]),
        y: labels[rowIndex],
        text: improvementLabels[rowIndex][columnIndex],
        showarrow: false,
        font: {
          color: Math.abs(value) >= colorLimit * 0.55 ? "#ffffff" : plotColors.ink,
          size: 11,
        },
      })),
    ),
  };
  // Relative changes give areas with different price levels a common scale.
  plotly.react(
    "area-comparison-chart",
    [
      {
        x: comparisonModels.map((model) => t(forecastNames[model])),
        y: labels,
        z: improvementMatrix,
        type: "heatmap",
        zmin: -colorLimit,
        zmid: 0,
        zmax: colorLimit,
        colorscale: [
          [0, plotColors.divergingLow],
          [0.5, "#f7f7f7"],
          [1, plotColors.divergingHigh],
        ],
        colorbar: { title: { text: t("MAE change (%)<br>+ lower / − higher") } },
        text: improvementLabels,
        hovertemplate: t("%{y}<br>%{x}<br>MAE change %{text}<extra></extra>"),
      },
    ],
    layout,
    plotConfig,
  );

  const winnerCounts = areaOrder.reduce((counts, area) => {
    const winner = areaForecasts(area).reduce((left, right) =>
      left.mae_yen_per_kwh <= right.mae_yen_per_kwh ? left : right,
    );
    counts[winner.model_name] = (counts[winner.model_name] || 0) + 1;
    return counts;
  }, {});
  const winnerSummary = Object.entries(winnerCounts)
    .sort((left, right) => right[1] - left[1])
    .map(([model, count]) => isJapanese()
      ? t(forecastNames[model]) + "が" + count + "エリア"
      : t(forecastNames[model]) + " led in " + count + (count === 1 ? " area" : " areas"))
    .join(isJapanese() ? "、" : ", ");

  setText(
    "area-statement",
    isJapanese()
      ? "平均絶対誤差（MAE）が最小となったエリアを手法別に数えると、" + winnerSummary + "。全国で共通して最良の手法はなかった。どの方法で価格の動きを表すとよいかは、地域によって変わる可能性がある。今回の評価期間だけでは、同じ手法が今後も優位かどうかはわからない。"
      : "By mean absolute error, " + winnerSummary + ". No method won nationwide. " +
      "The most useful representation may vary by area, but one evaluation period cannot establish a persistent advantage.",
  );
}

function renderAreaDetail(area) {
  document.querySelectorAll("[data-area]").forEach((button) => {
    const selected = button.dataset.area === area;
    button.classList.toggle("active", selected);
    button.setAttribute("aria-pressed", String(selected));
  });
  const description = areaComparison.descriptions.find(
    (item) => item.area === area,
  );
  setText("area-detail-title", t(areaNames[area]));
  setText(
    "area-detail-note",
    isJapanese()
      ? "平均価格 " + decimal.format(description.mean_yen_per_kwh) +
        " 円/kWh、99パーセンタイル " + decimal.format(description.q99_yen_per_kwh) +
        " 円/kWh、48コマ前との自己相関 " + description.lag_1_day_autocorrelation.toFixed(3)
      : "Mean price " +
      decimal.format(description.mean_yen_per_kwh) +
      " JPY/kWh, 99th percentile " +
      decimal.format(description.q99_yen_per_kwh) +
      " JPY/kWh, lag-48 autocorrelation " +
      description.lag_1_day_autocorrelation.toFixed(3),
  );

  document.getElementById("area-forecast-rows").innerHTML = areaForecasts(area)
    .map(
      (item) =>
        "<tr><th>" +
        t(forecastNames[item.model_name]) +
        "</th><td>" +
        decimal.format(item.mae_yen_per_kwh) +
        "</td><td>" +
        decimal.format(item.rmse_yen_per_kwh) +
        "</td><td>" +
        (item.spike_mae_yen_per_kwh === null
          ? "—"
          : decimal.format(item.spike_mae_yen_per_kwh)) +
        "</td></tr>",
    )
    .join("");

  const risks = areaComparison.risk_metrics
    .filter((item) => item.area === area)
    .sort(
      (left, right) =>
        backtestMethodOrder.indexOf(left.method) -
          backtestMethodOrder.indexOf(right.method) ||
        left.confidence_level - right.confidence_level,
    );
  document.getElementById("area-risk-rows").innerHTML = risks
    .map(
      (item) =>
        "<tr><th>" +
        t(methodNames[item.method]) +
        "</th><td>" +
        Math.round(item.confidence_level * 100) +
        "%</td><td>" +
        percent.format(item.observed_rate) +
        "</td><td>" +
        formatPValue(item.kupiec_p_value) +
        "</td></tr>",
    )
    .join("");
}

document.getElementById("area-selector").innerHTML = areaOrder
  .map(
    (area) =>
      '<button type="button" data-area="' +
      area +
      '">' +
      t(areaNames[area]) +
      "</button>",
  )
  .join("");
document.querySelectorAll("[data-area]").forEach((button) => {
  button.addEventListener("click", () => renderAreaDetail(button.dataset.area));
});

renderAreaOverview();
renderAreaDetail("tokyo");

languageButton.addEventListener("click", () => {
  const area = document.querySelector('[data-area][aria-pressed="true"]').dataset.area;
  switchLanguage();
  renderDashboard();
  document.querySelectorAll("[data-area]").forEach((button) => {
    button.textContent = t(areaNames[button.dataset.area]);
  });
  renderAreaOverview();
  renderAreaDetail(area);
});
