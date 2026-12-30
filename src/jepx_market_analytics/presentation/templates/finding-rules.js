"use strict";

// Derive each finding from the observed direction and test results in the published JSON.
(function exposeFindingRules(root, factory) {
  const rules = factory();
  if (typeof module === "object" && module.exports) module.exports = rules;
  root.dashboardFindingRules = rules;
}(globalThis, () => {
  const learnedModels = new Set(["ridge", "lightgbm", "mlp"]);

  function classifyRollingForecast(modelStability, pairedComparisons) {
    const learned = pairedComparisons.filter((item) => learnedModels.has(item.candidate_model));
    const winners = modelStability.filter(
      (item) => learnedModels.has(item.model_name) && item.best_origin_count > 0,
    );
    const unique = winners.length === 1
      && winners[0].best_origin_count === winners[0].origin_count;
    return {
      allImproveBaseline: learned.length > 0 && learned.every((item) => item.confidence_upper < 0),
      uniqueBestModel: unique ? winners[0].model_name : null,
      winners,
    };
  }

  function classifyPathRisk(summaries, confidenceLevel = 0.95) {
    const selected = summaries.filter((item) => item.confidence_level === confidenceLevel);
    const nominalRate = Number((1 - confidenceLevel).toFixed(12));
    const rates = selected.map((item) => item.exceedance_rate);
    let direction = "mixed";
    if (rates.length > 0 && rates.every((rate) => rate < nominalRate)) direction = "broad";
    if (rates.length > 0 && rates.every((rate) => rate > nominalRate)) direction = "narrow";
    return {
      direction,
      nominalRate,
      allKupiecRejected: selected.length > 0 && selected.every((item) => item.kupiec_p_value < 0.05),
      maximumRate: Math.max(...rates),
    };
  }

  function classifyBacktest(methods, confidenceLevel = 0.99) {
    const selected = methods.filter((item) => item.confidence_level === confidenceLevel);
    const nominalRate = Number((1 - confidenceLevel).toFixed(12));
    const closest = selected.reduce((left, right) => (
      Math.abs(left.kupiec.observed_rate - nominalRate)
        <= Math.abs(right.kupiec.observed_rate - nominalRate) ? left : right
    ));
    return {
      closestMethod: closest.method,
      closestObservedRate: closest.kupiec.observed_rate,
      allFrequencyRejected: selected.every((item) => item.kupiec.p_value < 0.05),
      allIndependenceRejected: selected.every(
        (item) => item.christoffersen.independence_p_value < 0.05,
      ),
    };
  }

  return { classifyBacktest, classifyPathRisk, classifyRollingForecast };
}));
