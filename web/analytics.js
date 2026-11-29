const percent = (value, digits = 1) => value == null ? "Unavailable" : `${format(value * 100, digits)}%`;
const abbreviated = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
const chartDrawers = new WeakMap();
const chartObserver = typeof ResizeObserver === "function" ? new ResizeObserver(entries => {
  entries.forEach(({ target, contentRect }) => chartDrawers.get(target)?.(contentRect.width, contentRect.height));
}) : null;

function clearCharts(container) {
  container.querySelectorAll("canvas").forEach(canvas => chartObserver?.unobserve(canvas));
}

function plot(title, description, options) {
  const figure = element("figure", null, "analytics-chart");
  const canvas = element("canvas");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", `${title}. ${description}`);
  figure.append(element("figcaption", title), canvas, element("p", description, "analytics-note"));
  const draw = (width, height) => {
    if (width < 150 || height < 100 || typeof CanvasRenderingContext2D === "undefined") return;
    const context = canvas.getContext("2d");
    if (!context) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(width * ratio);
    canvas.height = Math.round(height * ratio);
    context.scale(ratio, ratio);
    const { minX, maxX, maxY, series, xFormat, yFormat, xTitle, yTitle } = options;
    const left = 47, top = 24, right = width - 16, bottom = height - 44;
    const x = value => left + ((value - minX) / (maxX - minX)) * (right - left);
    const y = value => bottom - (value / maxY) * (bottom - top);
    const move = ([px, py]) => context.moveTo(x(px), y(py));
    const line = ([px, py]) => context.lineTo(x(px), y(py));
    const colors = { observed: "#3c6b58", predicted: "#b54431", reference: "#a4a9a0" };
    context.font = '11px "Segoe UI", sans-serif';
    context.fillStyle = "#555b53";
    context.textAlign = "left";
    context.fillText(yTitle, left, 13, right - left);
    for (let index = 0; index <= 4; index++) {
      const value = index * maxY / 4;
      const position = y(value);
      context.beginPath();
      context.strokeStyle = "#dedfd7";
      context.moveTo(left, position);
      context.lineTo(right, position);
      context.stroke();
      context.textAlign = "right";
      context.fillText(yFormat(value), left - 8, position + 4, left - 8);
    }
    for (const position of [0, .5, 1]) {
      const value = minX + position * (maxX - minX);
      context.fillStyle = "#555b53";
      context.textAlign = position === 0 ? "left" : position === 1 ? "right" : "center";
      context.fillText(xFormat(value), x(value), bottom + 16);
    }
    context.textAlign = "center";
    context.fillText(xTitle, (left + right) / 2, height - 6, right - left);
    if (options.shade) {
      context.beginPath();
      move(options.shade[0]);
      options.shade.slice(1).forEach(line);
      context.closePath();
      context.fillStyle = "rgba(181, 68, 49, .14)";
      context.fill();
    }
    (options.intervals || []).forEach(([score, lower, upper]) => {
      context.beginPath();
      context.strokeStyle = "rgba(60, 107, 88, .46)";
      move([score, lower]);
      line([score, upper]);
      context.stroke();
    });
    if (options.marker != null) {
      context.beginPath();
      context.strokeStyle = colors.predicted;
      context.setLineDash([3, 4]);
      move([options.marker, 0]);
      line([options.marker, maxY]);
      context.stroke();
      context.setLineDash([]);
    }
    for (const entry of series) {
      context.beginPath();
      context.strokeStyle = context.fillStyle = colors[entry.kind];
      context.setLineDash(entry.dashed ? [5, 4] : []);
      context.lineWidth = entry.kind === "reference" ? 1 : 2;
      move(entry.points[0]);
      entry.points.slice(1).forEach(line);
      context.stroke();
      context.setLineDash([]);
      if (entry.kind !== "reference") {
        entry.points.forEach(([px, py]) => {
          context.beginPath();
          context.arc(x(px), y(py), 3.5, 0, Math.PI * 2);
          context.fill();
        });
      }
    }
  };
  if (chartObserver) {
    chartDrawers.set(canvas, draw);
    chartObserver.observe(canvas);
  } else {
    requestAnimationFrame(() => draw(canvas.clientWidth, canvas.clientHeight));
  }
  return figure;
}

function statBox(label, value, note) {
  const item = element("div", null, "analytics-stat");
  item.append(element("span", label), element("strong", value));
  if (note) item.append(element("small", note));
  return item;
}

function comparisonBars(entries, maximum) {
  const graph = element("div", null, "comparison-bars");
  for (const [label, value, text, color] of entries) {
    if (value == null) continue;
    const row = element("div", null, "comparison-bar");
    const name = element("span", label), result = element("strong", text);
    const meter = element("meter", null, color || "");
    meter.min = 0;
    meter.max = Math.max(maximum, 1e-8);
    meter.value = value;
    meter.setAttribute("aria-label", label);
    meter.setAttribute("aria-valuetext", text);
    row.append(name, result, meter);
    graph.append(row);
  }
  return graph;
}

function renderPredictionStatistics(result) {
  const score = result.historical_probability;
  const statistics = result.statistics || {};
  const historical = statistics.holdout_metrics || {};
  const calibration = statistics.holdout_reliability || [];
  const section = element("section", null, "analytics-panel");
  const summary = element("div", null, "analytics-stats");
  summary.append(statBox("Estimated probability", percent(score), "Chance of meeting the historical high-reach benchmark"));
  if (statistics.training_baseline != null) summary.append(statBox("Training base rate", percent(statistics.training_baseline), "Share of training posts that met the benchmark"));
  section.append(summary);
  const benchmarks = [
    ["Your estimate", score, percent(score), "current-reading"],
    ["Typical validation estimate", statistics.selection_quantiles?.p50, percent(statistics.selection_quantiles?.p50)],
    ["90th percentile validation estimate", statistics.selection_quantiles?.p90, percent(statistics.selection_quantiles?.p90)],
  ];
  if (statistics.selection_quantiles?.p50 != null) {
    section.append(element("h3", "How this estimate compares"), comparisonBars(benchmarks, Math.max(.1, score, statistics.selection_quantiles.p90 || 0)));
  }
  if (calibration.length) {
    const details = disclosure("How the model performed");
    const largest = Math.max(score, ...calibration.flatMap(group => [group.predicted, group.observed_interval_95[1]]));
    const upper = Math.min(1, Math.max(.1, Math.ceil(largest * 10) / 10));
    const bins = calibration.map(group => [group.predicted, group.observed]);
    details.append(plot("Predicted vs. observed reach", "Green points show observed rates. Vertical bars show 95% Wilson ranges for each group. The dashed red line marks your estimate.", {
      minX: 0, maxX: upper, maxY: upper, marker: score, xFormat: value => percent(value), yFormat: value => percent(value),
      xTitle: "Average model estimate", yTitle: "Observed high-reach rate",
      intervals: calibration.map(group => [group.predicted, ...group.observed_interval_95]),
      series: [{ kind: "reference", dashed: true, points: [[0, 0], [upper, upper]] }, { kind: "observed", points: bins }],
    }));
    const group = statistics.holdout_score_group;
    if (group) details.append(element("p", `Among ${format(group.rows)} holdout posts in this score group, ${percent(group.observed)} met the benchmark.`, "analytics-note"));
    details.append(table(["Holdout posts", "Average precision", "ROC AUC", "Brier score"], [[format(historical.rows), format(historical.average_precision, 3), format(historical.roc_auc, 3), format(historical.brier, 4)]], "Historical holdout model metrics"));
    const data = disclosure("View calibration values");
    data.append(table(["Posts", "Predicted", "Observed", "Observed 95% range"], calibration.map(bin => [
      format(bin.rows), percent(bin.predicted), percent(bin.observed), bin.observed_interval_95.map(value => percent(value)).join(" to "),
    ]), "Calibration by score group"));
    details.append(data, element("p", statistics.evaluation_scope, "analytics-note"));
    section.append(details);
  }
  return section;
}

function renderGrowth(growth) {
  const section = element("section", null, "analytics-panel");
  const summary = element("div", null, "analytics-stats");
  const projected = growth.projection;
  const points = growth.points.map(point => [point.age_days, point.views]);
  const last = points.at(-1);
  const signedChange = `${growth.view_change > 0 ? "+" : ""}${format(growth.view_change)}`;
  summary.append(statBox("Recorded view change", signedChange, `Over ${format(growth.elapsed_days, 2)} days`));
  if (growth.relative_change != null) summary.append(statBox("Change from first reading", percent(growth.relative_change)));
  if (growth.views_per_day != null) summary.append(statBox("Average change per day", format(growth.views_per_day, 1)));
  if (projected) summary.append(statBox(`${format(projected.horizon_hours, 1)}-hour scenario`, format(projected.views), "If recent rates continue"));
  const series = [{ kind: "observed", points }];
  let shade;
  if (projected) {
    series.push({ kind: "predicted", dashed: true, points: [last, [projected.age_days, projected.views]] });
    shade = [last, [projected.age_days, projected.lower_scenario], [projected.age_days, projected.upper_scenario]];
  }
  const highest = Math.max(1, projected?.upper_scenario || 0, ...growth.points.map(point => point.views));
  const grid = 10 ** Math.floor(Math.log10(highest));
  const caption = projected ? `The dashed line extends the recent median rate. The shaded range, ${format(projected.lower_scenario)} to ${format(projected.upper_scenario)} views, reflects the middle 50% of recent rates.` : "Each point is one recorded count for this post.";
  section.append(plot("View growth over time", caption, {
    minX: points[0][0], maxX: projected?.age_days ?? last[0], maxY: Math.ceil(highest / grid * 4) / 4 * grid,
    xFormat: value => format(value, 2), yFormat: value => abbreviated.format(value), xTitle: "Days since posting",
    yTitle: "Cumulative views", series, shade,
  }), summary);
  if (growth.count_decreased) section.append(element("p", "A recorded count went down. Check for a count correction or mismatched reporting sources.", "analytics-note"));
  const detail = disclosure("View recorded counts");
  detail.append(table(["Post age in days", "Views"], points.map(([age, views]) => [format(age, 3), format(views)]), "Recorded view growth points"));
  section.append(detail);
  return section;
}

function renderPublishedStatistics(statistics, output) {
  if (statistics.growth) output.append(renderGrowth(statistics.growth));
  if (statistics.retention) {
    const watch = statistics.retention;
    const section = element("section", null, "analytics-panel");
    const summary = element("div", null, "analytics-stats");
    if (watch.average_watch_seconds != null) summary.append(statBox("Average watch time", `${format(watch.average_watch_seconds, 1)} sec`));
    if (watch.completion_rate != null) summary.append(statBox("Watched to the end", percent(watch.completion_rate)));
    section.append(element("h3", "Your watch metrics"), summary);
    output.append(section);
  }
  const reach = statistics.reach;
  const engagement = statistics.engagement || [];
  const views = reach?.historical_quantiles;
  if (views?.p50 == null && !engagement.length) return;
  const details = disclosure("Historical comparisons");
  if (views?.p50 != null) {
    details.append(element("p", `${format(reach.reference_posts)} historical posts measured in the ${reach.age_band} age group.`, "analytics-note"));
    const bars = [["Your views", reach.views, format(reach.views), "current-reading"],
      ["Historical median", views.p50, format(views.p50)], ["Historical 95th percentile", views.p95, format(views.p95)]];
    details.append(comparisonBars(bars, Math.max(reach.views, views.p50, views.p95 || 0)));
  }
  if (engagement.length) {
    details.append(table(["Action", "Your rate / 1,000 views", "Historical median", "Middle 50%"], engagement.map(metric => {
      const reference = metric.historical_quantiles;
      const range = reference.p25 == null || reference.p75 == null ? "Unavailable" : `${format(reference.p25, 1)} to ${format(reference.p75, 1)}`;
      return [metric.label, format(metric.per_1000, 1), format(reference.p50, 1), range];
    }), "Audience response compared with historical posts"));
    details.append(element("p", "Reference rates use posts of similar age and view count when that sample is available.", "analytics-note"));
  }
  output.append(details);
}
