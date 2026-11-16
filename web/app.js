const $ = (selector, parent = document) => parent.querySelector(selector);
const format = (value, digits = 0) => value == null ? "Unavailable" : Number(value).toLocaleString(undefined, {maximumFractionDigits: digits});
let metadata;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function selectTab(name) {
  document.querySelectorAll(".tab-panel").forEach(panel => panel.classList.toggle("hidden", panel.id !== `tab-${name}`));
  document.querySelectorAll(".nav-button").forEach(button => {
    const active = button.dataset.tab === name;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
  });
}
document.querySelectorAll("[data-tab]").forEach(button => button.addEventListener("click", () => selectTab(button.dataset.tab)));
$("#evidence-link").addEventListener("click", event => {event.preventDefault(); selectTab("evidence");});

async function request(path, payload) {
  const headers = {"Content-Type": "application/json"};
  const key = $("#api-key").value;
  if (key) headers["X-API-Key"] = key;
  const response = await fetch(path, payload === undefined ? {} : {method: "POST", headers, body: JSON.stringify(payload)});
  const result = await response.json();
  if (!response.ok) {
    const detail = typeof result.detail === "string" ? result.detail : (result.detail || []).map(item => `${item.loc.join(".")}: ${item.msg}`).join("; ");
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return result;
}

function table(headers, rows) {
  const wrapper = element("div", null, "table-wrap");
  const content = element("table");
  const head = element("thead");
  const heading = element("tr");
  headers.forEach(label => heading.append(element("th", label)));
  head.append(heading);
  content.append(head);
  const body = element("tbody");
  rows.forEach(values => {
    const row = element("tr");
    values.forEach(value => row.append(element("td", value)));
    body.append(row);
  });
  content.append(body);
  wrapper.append(content);
  return wrapper;
}

async function runForm(event, endpoint, readInput, render) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = $("button[type=submit]", form);
  const output = $(endpoint === "predict" ? "#predict-result" : "#benchmark-result");
  button.disabled = true;
  output.setAttribute("aria-busy", "true");
  output.replaceChildren(element("p", "Calculating against the saved historical model…"));
  try { render(await request(`/api/${endpoint}`, readInput(new FormData(form))), output); }
  catch (error) { output.replaceChildren(element("h3", "Unable to calculate"), element("p", error.message, "error notice")); }
  finally { button.disabled = false; output.removeAttribute("aria-busy"); }
}

$("#predict-form").addEventListener("submit", event => runForm(event, "predict", fields => ({
  duration: Number(fields.get("duration")), caption: fields.get("caption"),
  challenges: fields.get("challenges").split(",").map(value => value.trim().replace(/^#/, "")).filter(Boolean),
  scheduled_at: new Date(fields.get("scheduled_at")).toISOString(),
  music_duration: fields.get("music_duration") ? Number(fields.get("music_duration")) : null,
  music_original: fields.get("music_original"), poi_category: fields.get("poi_category") || null, poi_type: fields.get("poi_type") || null,
}), (result, output) => {
  output.replaceChildren(element("span", "HISTORICAL MODEL ESTIMATE", "eyebrow"), element("div", `${format(result.historical_probability * 100, 1)}%`, "score"), element("span", "Estimated probability for the defined historical target", "score-label"));
  const meter = element("meter"); meter.min = 0; meter.max = 1; meter.value = result.historical_probability; meter.setAttribute("aria-label", "Historical outcome probability"); output.append(meter);
  output.append(element("p", result.above_decision_threshold ? "Above the validation-selected decision threshold." : "Below the validation-selected decision threshold."));
  const warnings = element("ul"); result.warnings.forEach(warning => warnings.append(element("li", warning))); output.append(warnings);
  output.append(element("div", `Model run ${result.run_id} · decision threshold ${format(result.threshold * 100, 1)}%`, "result-footnote"));
}));

$("#benchmark-form").addEventListener("submit", event => runForm(event, "benchmark", fields => {
  const payload = {views: Number(fields.get("views")), age_days: Number(fields.get("age_days"))};
  ["likes", "comments", "shares", "saves"].forEach(name => {payload[name] = fields.get(name) === "" ? null : Number(fields.get(name));});
  return payload;
}, (result, output) => {
  output.replaceChildren(element("span", `${result.age_band} · HISTORICAL COHORT`, "eyebrow"), element("h3", result.age_adjusted_viral ? "Above the age-adjusted benchmark" : "Below the age-adjusted benchmark"), element("div", `${format(result.views_to_cutoff_ratio, 2)}×`, "score"), element("p", `Your views relative to the cohort’s 95th-percentile cutoff of ${format(result.view_cutoff)} views. Reference: ${format(result.reference_rows)} training videos.`));
  output.append(table(["Engagement", "Per view"], Object.entries(result.engagement_rates).map(([key, value]) => [key.replace("_per_view", ""), value == null ? "Not provided" : `${format(value * 100, 2)}%`])));
  output.append(element("div", result.interpretation, "result-footnote"));
}));

function showEvidence(data) {
  const container = $("#evidence-content");
  container.replaceChildren(element("h3", `Selected model: ${data.selected_model.replaceAll("_", " ")}`), element("p", `Run ${data.run_id}. Base-model outcomes were available before ${data.config.validation_start.slice(0, 10)}; calibration and model selection used labels available before ${data.config.test_start.slice(0, 10)}. The test contains later posts.`, "evidence-copy"));
  const metricGrid = element("div", null, "metric-grid");
  [[data.test_metrics.average_precision, "Test average precision"], [data.test_metrics.brier, "Test Brier score (lower is better)"], [data.test_metrics.prevalence, "Positive prevalence on test"]].forEach(([value, title]) => {
    const item = element("div", null, "metric"); item.append(element("strong", format(value, 3)), element("span", title)); metricGrid.append(item);
  });
  container.append(metricGrid, element("h4", "Split coverage"), table(["Split", "Eligible posts", "Labeled posts", "Coverage"], data.coverage.map(row => [row.split, format(row.eligible_rows), format(row.labeled_rows), `${format(row.coverage * 100, 1)}%`])));
  container.append(element("h4", "Model selection on held-out validation rows"), table(["Candidate", "Average precision", "Brier"], data.comparison.map(row => [row.model.replaceAll("_", " "), format(row.average_precision, 3), format(row.brier, 3)])));
  container.append(element("h4", "Training-derived view cutoffs"), table(["Age band", "Training posts", "View cutoff"], data.cohorts.map(row => [row.age_band, format(row.sample_size), row.supported ? format(row.view_cutoff) : "Unsupported"])));
  const list = element("ul", null, "evidence-copy"); data.limitations.forEach(text => list.append(element("li", text))); container.append(element("h4", "What the results cannot establish"), list);
}

const dateInput = $("[name=scheduled_at]");
const localNow = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
dateInput.value = localNow;
$("#example").addEventListener("click", () => {
  const form = $("#predict-form");
  form.elements.caption.value = "A quick recipe for busy evenings. What would you add?";
  form.elements.duration.value = "30";
  form.elements.challenges.value = "cooking, recipe";
  form.elements.music_duration.value = "45";
  form.elements.music_original.value = "original";
  form.elements.poi_category.value = "Food and Drink";
});

request("/api/model").then(data => {
  metadata = data;
  $("#status").textContent = `● Model ready · ${metadata.run_id}`;
  showEvidence(metadata);
}).catch(error => {
  $("#status").textContent = "Model unavailable";
  $("#service-error").textContent = `${error.message} The interface will work when a compatible trained model is available.`;
  $("#service-error").classList.remove("hidden");
});
