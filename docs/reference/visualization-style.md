# Visualization guidelines

[日本語](../ja/reference/visualization-style.md) · [Documentation](../README.md)

Updated 2026-10-10

## Purpose

Use a consistent journal style for figures generated from recorded results so readers can inspect study conditions, comparisons, uncertainty and limitations. Figures support the written results and machine-readable artifacts. Avoid interface decoration such as cards, excessive accents and large headings. Use a white background, sans-serif type, thin axes and restrained titles.

These conventions cover public Matplotlib SVGs and the conceptual analysis flow diagram, which has no data coordinates. See the [static dashboard design](../design/dashboard.md) for Plotly layouts. Maintain colors, text sizes, line widths and export logic in `presentation/figure_style.py` and `presentation/figure_output.py` without copying them into individual figures.

## Figure structure

Address 1 research question per figure. State the subject, measure and comparison briefly in the title. Omit judgments such as “good,” “effective” or “almost none.” Label multiple panels `(a)`, `(b)`, `(c)` from the left for reference in the text.

Organize information at 3 levels.

1. The figure title identifies the subject and comparison.
2. Panel titles and axes give variables, units and direction of comparison.
3. Notes provide the dates, sample size, estimation window, resample count and other conditions needed to interpret values.

Explain interpretation, limits on causal claims and generalizability in the text or caption. Keep long conclusions out of the figure.

## Shared settings

| Element | Convention | Reason |
| --- | --- | --- |
| Figure title | 10.5 pt, left-aligned, regular | Keep a consistent hierarchy below document headings |
| Panel title | 9 pt, left-aligned, regular | Align panel identifiers and metric names |
| Axes and ticks | Axis labels 8.5 pt, ticks at least 7.5 pt | Retain legibility at the standard README and report width |
| Data lines | 1.1 pt | Stand out against the grid without decorative weight |
| Reference lines | 0.8 pt, normally dashed | Distinguish from data lines without relying on color |
| Markers | Normally 4.8 pt | Keep point estimates legible with limited overlap |
| Grid | Main comparison axis only, 0.45 pt | Help read values without obscuring the data |
| Legend | 1 frameless legend per figure | Avoid repeating information across panels and preserve plotting space |

If text would fall below 8 pt at the final width, split the figure or move information into a table. Do not reduce type size just to fit a single figure.

## Color and identification

| Role | Color | Use |
| --- | --- | --- |
| Primary series | `#1f4e79` | Points and lines for the main comparison |
| Secondary series | `#687f8f` | Independent second series |
| Higher loss or test rejection | `#9b4a32` | Only where the sign or decision carries meaning |
| Baseline | `#4d4d4d` | Simple baselines, nominal values and references |
| Connectors and ranges | `#c7c7c7` | Connections between points and auxiliary intervals |
| Text and grid | `#111111`, `#dddddd` | Text and guide lines |

Color should not communicate a judgment by itself. Also distinguish main and reference series with shapes such as circles and squares or solid and dashed lines. Center diverging scales on zero and assign equal intensity to positive and negative values of equal magnitude.

## Choosing marks and scales

Prefer points and intervals for means, estimates and uncertainty. Reserve bars for comparing magnitudes from zero. Connect paired before-and-after values with thin lines. Mark 1 as the reference for ratios and 0 for differences.

Use common axis ranges and transformations for comparable panels. Separate panels with incompatible units or metrics and label the differences explicitly. Use logarithmic scales, broken axes and bars with nonzero baselines only when necessary and disclose the choice in the figure or caption.

Reserve heatmaps for many comparisons of the same type. Include cell values and identify the color scale, zero and units on the color bar. Conceptual diagrams show processing order and boundaries without implying quantitative magnitude.

## Uncertainty and tests

Distinguish minimum-to-maximum ranges across origins, confidence intervals and prediction intervals with different line styles. Name the interval type in a panel title or axis label.

For baseline comparisons, label the axis as candidate minus baseline and show a zero line. For tests, distinguish rejection and non-rejection by shape and avoid color emphasis reserved only for significant results. Failure to reject does not establish fit or equivalence.

Titles must distinguish descriptive summaries, fixed-split comparisons and multiple-origin inference. Annotate the same dates, sample size and evaluation unit as the report.

## Units and formatting

Place units on the axes without repeating them for each value. Use yen or millions of yen according to scale, yen/kWh for prices, MWh for energy and % for proportions. Distinguish changes in percentage points from percentage changes.

Use consistent precision within each metric. Make decisions about signs and rejection from unrounded machine-readable values, especially when displayed numbers round to zero.

## SVG and accessibility

Include the following in every public SVG.

- `role="img"`
- A `<title>` with the figure title
- A `<desc>` explaining subject, metric and comparison
- References to both elements via `aria-labelledby`
- Export settings that preserve text without converting it to paths

Describe the comparison without listing all values. Use markers, line patterns, position and numerical annotations alongside color. Make the same principal values available in a static figure or table without requiring interaction.

## Generation and review

Generate figures from frozen JSON or CSV inputs and leave the SVGs unedited. Check the following after a change.

1. Titles do not presuppose conclusions.
2. Panel identifiers, axes, units and the direction of comparison are clear.
3. Comparable axes use common scales.
4. Readers can identify interval types and reference lines.
5. Series and decisions remain distinguishable without color.
6. At README width and on narrow screens, text, legends and notes remain visible without clipping or obscuring data.
7. Generated SVGs include `<title>`, `<desc>` and the attributes referencing them.
8. Reported values agree with the frozen artifacts.

Regenerate changed figures with `make figures`. Run document validation, figure contract tests and the Git diff whitespace check.
