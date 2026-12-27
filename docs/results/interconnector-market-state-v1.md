# Interconnector congestion and area spreads

[日本語](../ja/results/interconnector-market-state-v1.md) · [Documentation](../README.md)

Updated 2026-10-13

## How to read this analysis

| Item | Definition |
| --- | --- |
| Purpose | Describe how interconnector use coincides with price separation between adjacent areas in the same half-hour slot. |
| Question | Within the rows where capacity permits classification, do price separation rates and spreads differ between congested and uncongested periods? |
| Measures | Counts by congestion status including unclassifiable rows, price separation rates by status, absolute spreads and price responses to 1,000 MW. |
| Scope of the conclusion | Congestion and price separation often coincide where capacity permits classification. This association does not establish causality or predictive power before delivery. |

## Conclusion

Across 255,436 classifiable half-hour observations by interconnector or fence from April 1, 2025 through October 3, 2026, prices separated in 68.5% of congested observations and 6.0% of uncongested observations. Mean absolute spreads after direction alignment were 3.39 and 0.17 JPY/kWh respectively. Another 7,148 observations with zero available capacity formed a separate unclassified group.

For an extra 1,000 MW of buying or selling, the mean maximum absolute JEPX price response was 0.691 JPY/kWh with congestion and 0.683 without. Over this period, interconnector constraints coincided with adjacent area spreads but showed little apparent association with high system-wide sensitivity.

Derived from public JEPX and OCCTO data.

## Definition

Let $\mathcal T$ denote the set of half-hour slots, $\mathcal L$ the set of boundaries and $\mathcal A$ the set of JEPX areas. For $t\in\mathcal T$ and $l\in\mathcal L$ let $F_{l,t}\in\mathbb R$ MW denote scheduled flow in the flow direction and $H_{l,t}\in\mathbb R$ MW the remaining capacity in that direction. Available capacity after margins $K_{l,t}$ and utilization $U_{l,t}$ are given below.

```math
K_{l,t}=|F_{l,t}+H_{l,t}|,
\qquad
U_{l,t}=\frac{|F_{l,t}|}{K_{l,t}},
\qquad
(t,l)\in\mathcal T\times\mathcal L.
```

OCCTO defines remaining capacity as operating capacity less the margin and scheduled flow. Restoring $K_{l,t}$ gives the capacity available for market allocation as the denominator. Compute $U_{l,t}$ for each five-minute observation in a half-hour slot. A maximum of at least 0.99 indicates congestion and a lower maximum indicates no congestion. Rows with zero available capacity have no defined ratio. They enter neither the congestion rate denominator nor the price separation rates by status. Five-minute observations with opposite signs in the forward and reverse scheduled flow fields also lack a unique direction and are excluded from utilization.

At boundary $l$ let $\mathcal S_l\subseteq\mathcal A$ and $\mathcal R_l\subseteq\mathcal A$ denote the sending and receiving area sets in the forward direction. Define their respective prices $P^{\mathrm{source}}_{l,t}$ and $P^{\mathrm{sink}}_{l,t}$ only if prices on each side agree within $10^{-6}$ JPY/kWh. The forward spread follows.

```math
\Delta P_{l,t}
=P^{\mathrm{sink}}_{l,t}-P^{\mathrm{source}}_{l,t}.
```

Reversing the sign for reverse scheduled flows also produces a stored spread that is positive when the receiving side in the flow direction costs more. Where a side of the Hokuriku, Chubu or Kansai fence contains several areas with different prices, the analysis excludes that slot from boundary price aggregates. An average could imply a boundary price that no area recorded.

## Aggregate results

| Metric | Results |
| --- | ---: |
| All boundary and half-hour pairs | 281,286 |
| Rows with known direction, capacity and boundary prices | 262,584 |
| Rows with differing prices on a multi-area side | 18,219 |
| Rows classified by congestion status | 255,436 |
| Unclassified rows (zero available capacity) | 7,148 |
| Unclassified rows with price separation | 3,861 |
| Congested rows | 92,799 |
| Uncongested rows | 162,637 |
| Rows with price separation | 77,123 |
| Congested rows with price separation | 63,526 |
| Separation rate with congestion | 68.5% |
| Separation rate without congestion | 6.0% |
| Mean absolute spread with congestion | 3.39 JPY/kWh |
| Mean absolute spread without congestion | 0.17 JPY/kWh |
| Mean 1,000 MW response with congestion | 0.691 JPY/kWh |
| Mean 1,000 MW response without congestion | 0.683 JPY/kWh |

Each boundary’s congestion rate uses its classifiable rows as the denominator. Rates reached 98.9% for Kansai–Shikoku, 52.4% for the Chubu fence, 49.6% for Chubu–Kansai and 46.0% for Tohoku–Tokyo. Kansai–Shikoku had 5,688 unclassified rows. Utilization equaled 1 on most classifiable rows there, giving a different distribution under the same threshold. The [summary CSV](interconnector-boundary-summary-v1.csv) separates classifiable and unclassified observations for all 13 series.

## Data quality and reclassification

The Chubu–Kansai, Chubu–Hokuriku and Hokuriku–Kansai sections run through March 12, 2026. The Chubu and Kansai fences start on March 13. The Hokuriku fence spans April 1, 2025 to October 3, 2026. The source CSV includes empty or partial rows around the change. Aggregation requires confirmed actual flow, scheduled flow, capacity and boundary prices.

Defined utilization values ranged from 0 to 1, with none exceeding 1. Prices separated in 3,861 of the 7,148 unclassified rows. A zero denominator precludes treating them as uncongested. For Chugoku–Kansai, 1,194 five-minute observations had opposite scheduled flow signs in the two directions, affecting 199 half-hour rows. Directional utilization was omitted for those observations.

## Limits of interpretation

Each row pairs a boundary with a half-hour slot. The same time occurs once per boundary. Overall percentages weight each boundary and time pair equally and cannot be read as fractions of national time slots. These statistics make no adjustment for season, time of day or differences among boundaries. They do not establish that congestion caused a spread.

JEPX publishes hypothetical prices at discrete changes in volume. These points give no Greeks, reconstructed order book or actual transaction costs. The study uses 0.99 as its own congestion threshold. It carries no official designation of market splitting by the provider.

See the [saved JSON](interconnector-market-state-v1.json) for machine-readable totals and the [OCCTO flow data audit](interconnector-data-v1.md) for input quality.
