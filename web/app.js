const $ = (selector, parent = document) => parent.querySelector(selector);
const format = (value, digits = 0) => value == null ? "Unavailable" : Number(value).toLocaleString(undefined, { maximumFractionDigits: digits });
const pages = {
  trends: { title: "Trending topics", eyebrow: "CONTENT DISCOVERY", heading: "Start with what people are searching.", description: "Explore Philippine search trends, check their source, and turn a relevant topic into your next content experiment." },
  predict: { title: "Quick estimate", eyebrow: "BEFORE YOU POST", heading: "Get an early sense of potential.", description: "Only have an idea? Check its planned details, or upload a draft for specific editing feedback." },
  video: { title: "Improve a draft", eyebrow: "BEFORE YOU POST", heading: "Build your video around the goal.", description: "Choose an audience or commerce goal. Review the draft, understand the evidence, and leave with one test to run." },
  link: { title: "Review a TikTok post", eyebrow: "AFTER YOU POST", heading: "Choose your next test from the data.", description: "Review reach and viewer response, or follow product interest through clicks, orders and earnings." },
  benchmark: { title: "Analyze my numbers", eyebrow: "YOUR RECORDED ANALYTICS", heading: "See which step needs a closer look.", description: "Use recorded audience or Shop analytics. Product reports work without a TikTok link or an AI call." },
};

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function icon(name, className = "") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", `icon ${className}`.trim());
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  svg.append(use);
  return svg;
}
function selectTab(name, navigate = false) {
  if (!Object.hasOwn(pages, name)) name = "video";
  const page = pages[name];
  document.querySelectorAll(".tab-panel").forEach(panel => panel.classList.toggle("hidden", panel.id !== `tab-${name}`));
  document.querySelectorAll(".nav-button").forEach(button => {
    const active = button.dataset.tab === name;
    button.classList.toggle("active", active);
    if (active) button.setAttribute("aria-current", "page"); else button.removeAttribute("aria-current");
  });
  $("#current-page").textContent = page.title;
  $("#page-eyebrow").textContent = page.eyebrow;
  $("#page-title").textContent = page.heading;
  $("#page-description").textContent = page.description;
  document.title = `${page.title} · Reach Lab`;
  if (navigate) {
    if (location.hash !== `#${name}`) history.pushState(null, "", `#${name}`);
    $("#page-title").focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "instant" });
  }
}
document.querySelectorAll("[data-tab], [data-nav]").forEach(button => button.addEventListener("click", event => {
  event.preventDefault();
  selectTab(button.dataset.tab || button.dataset.nav, true);
}));
window.addEventListener("popstate", () => selectTab(location.hash.slice(1)));
window.addEventListener("hashchange", () => selectTab(location.hash.slice(1)));
selectTab(location.hash.slice(1));

async function request(path, payload) {
  const isUpload = payload instanceof FormData;
  const headers = isUpload ? {} : { "Content-Type": "application/json" };
  let response;
  try {
    const needsReviewTime = isUpload || payload?.include_gemini === true;
    response = await fetch(path, { headers, signal: AbortSignal.timeout(needsReviewTime ? 300000 : 30000), ...(payload === undefined ? {} : { method: "POST", body: isUpload ? payload : JSON.stringify(payload) }) });
  } catch (error) {
    throw new Error(error.name === "TimeoutError" ? "The request took too long. Please try again." : "Couldn't reach the server. Check your connection and try again.");
  }
  let result;
  try { result = await response.json(); }
  catch { throw new Error(`The server returned an unexpected response (${response.status}). Please try again.`); }
  if (!response.ok) {
    const detail = typeof result.detail === "string" ? result.detail : (result.detail || []).map(item => `${item.loc.join(".")}: ${item.msg}`).join("; ");
    const wait = response.headers.get("Retry-After");
    const error = new Error((detail || `Request failed (${response.status})`) + (response.status === 429 && wait ? ` Retry after ${wait} seconds.` : ""));
    error.status = response.status;
    throw error;
  }
  return result;
}
function table(headers, rows, label) {
  const wrapper = element("div", null, "table-wrap");
  wrapper.tabIndex = 0;
  wrapper.setAttribute("role", "region");
  wrapper.setAttribute("aria-label", label);
  const content = element("table");
  const head = element("thead");
  const heading = element("tr");
  headers.forEach(label => { const th = element("th", label); th.scope = "col"; heading.append(th); });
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
function resultHeading(label, state = "Ready") {
  const heading = element("div", null, "result-heading");
  heading.append(element("span", label, "eyebrow"), element("span", state, "result-state"));
  return heading;
}
function footnote(text) {
  const node = element("div", null, "result-footnote");
  node.append(icon("info"), element("span", text));
  return node;
}
const formSnapshots = new WeakMap();
const fingerprint = form => JSON.stringify([...new FormData(form)].map(([key, value]) => [key, value instanceof File ? [value.name, value.size, value.lastModified] : value]));
function updateResultState(form, output) {
  if (!formSnapshots.has(form)) return;
  const state = $(".result-state", output);
  if (state) state.textContent = formSnapshots.get(form) === fingerprint(form) ? "Ready" : "Details changed · run again";
}
function showError(error, output, form) {
  const content = element("div", null, "error-result");
  content.append(icon("info", "result-icon"), element("h2", "Unable to calculate."), element("p", error.message, "error-message"));
  const retry = element("button", "Try again", "secondary-button");
  retry.type = "button";
  retry.addEventListener("click", () => {
    form.requestSubmit();
  });
  content.append(retry);
  output.replaceChildren(resultHeading("RESULT UNAVAILABLE", "Needs attention"), content);
}
async function runForm(event, endpoint, readInput, render) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = $("button[type=submit]", form);
  if (button.disabled) return;
  const viewName = endpoint === "inspect-link" ? "link" : endpoint === "commerce-report" ? "benchmark" : endpoint;
  const output = $(`#${viewName}-result`);
  const label = $(".button-label", button);
  const previousLabel = label.textContent;
  const snapshot = fingerprint(form);
  const submitFocus = document.activeElement;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  label.textContent = { predict: "Estimating potential…", benchmark: "Comparing performance…", "commerce-report": "Analyzing product performance…", video: "Analyzing video…", "inspect-link": "Inspecting TikTok…" }[endpoint];
  output.setAttribute("aria-busy", "true");
  output.classList.remove("is-updated");
  const loading = element("div", null, "loading-result");
  const indicator = element("span", null, "loading-indicator");
  indicator.setAttribute("aria-hidden", "true");
  loading.append(indicator, element("h2", endpoint === "video" ? "Looking at your draft." : endpoint === "inspect-link" ? "Checking your post." : "Finding some perspective."), element("p", endpoint === "video" ? "Preparing your editing priorities. If you included Gemini, the review can take a few minutes." : endpoint === "inspect-link" ? "Checking available counts and preparing your next steps. Optional AI interpretation may take a little longer." : "Comparing your details with the saved historical reference."));
  output.replaceChildren(resultHeading("WORKING ON IT", "In progress"), loading);
  try {
    render(await request(`/api/${endpoint}`, readInput(new FormData(form))), output);
    formSnapshots.set(form, snapshot);
    updateResultState(form, output);
  } catch (error) { formSnapshots.delete(form); showError(error, output, form); }
  finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    label.textContent = previousLabel;
    output.removeAttribute("aria-busy");
    output.classList.add("is-updated");
    // Bring a stacked result into view only when the user is still on this form.
    const focusUnchanged = document.activeElement === submitFocus || document.activeElement === document.body;
    if (!form.closest(".tab-panel").classList.contains("hidden") && matchMedia("(max-width: 980px)").matches && (focusUnchanged || output.contains(document.activeElement))) {
      output.focus({ preventScroll: true });
      output.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
    }
  }
}

$("#predict-form").addEventListener("submit", event => runForm(event, "predict", fields => ({
  duration: Number(fields.get("duration")), caption: fields.get("caption"),
  challenges: fields.get("challenges").split(",").map(value => value.trim().replace(/^#/, "")).filter(Boolean),
  scheduled_at: new Date(fields.get("scheduled_at")).toISOString(),
  music_duration: fields.get("music_duration") ? Number(fields.get("music_duration")) : null,
  music_original: fields.get("music_original") || "unknown", poi_category: fields.get("poi_category") || null, poi_type: fields.get("poi_type") || null,
}), renderPrediction));

function renderPrediction(result, output) {
  if (result.creator_report) { renderCreatorReport(result.creator_report, output); return; }
  output.replaceChildren(resultHeading("EARLY POTENTIAL"), element("h2", result.above_decision_threshold ? "Some encouraging historical signals." : "The details alone give limited confidence.", "creator-headline"), element("p", "This checks the planned details against past posts. Upload your draft to get a useful review of its opening, pacing and clarity.", "creator-summary"));
  const action = element("button", "Review my video draft", "secondary-button");
  action.type = "button";
  action.addEventListener("click", () => selectTab("video", true));
  output.append(action, predictionDetails(result), footnote("This estimate cannot assess your audience, editing or future views."));
}

function disclosure(title, className = "result-details") {
  const details = element("details", null, className);
  const summary = element("summary");
  summary.append(element("span", title), icon("chevron", "chevron"));
  details.append(summary);
  return details;
}

function predictionDetails(result) {
  const details = disclosure("About this estimate");
  details.append(element("p", `${format(result.historical_probability * 100, 1)}% estimated historical high-reach probability. The model's classification threshold is ${format(result.threshold * 100, 1)}%.`, "result-meta"));
  const warnings = element("ul");
  (result.warnings || []).forEach(warning => warnings.append(element("li", warning)));
  if (warnings.childElementCount) details.append(warnings);
  return details;
}

function timestamp(value) {
  const seconds = Math.max(0, Math.floor(Number(value)));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function renderCreatorReport(report, output) {
  const isDraft = report.mode === "draft";
  output.replaceChildren(resultHeading(isDraft ? "YOUR DRAFT REVIEW" : "YOUR PERFORMANCE REVIEW"), element("h2", report.headline, "creator-headline"), element("p", report.summary, "creator-summary"));
  const metrics = element("div", null, "creator-metrics");
  (report.metrics || []).slice(0, report.commerce_decision ? 4 : isDraft ? 2 : 4).forEach(metric => {
    const item = element("div", null, "creator-metric");
    if (["positive", "neutral", "caution", "negative"].includes(metric.tone)) item.classList.add(`tone-${metric.tone}`);
    item.append(element("span", metric.label, "creator-metric-label"), element("strong", metric.value), element("p", metric.meaning));
    metrics.append(item);
  });
  if (metrics.childElementCount) output.append(metrics);
  if (report.commerce_decision) {
    const decision = report.commerce_decision;
    const section = element("section", null, "commerce-decision");
    section.append(element("span", `${decision.goal_label} · ${decision.market === "PH" ? "Philippines" : decision.market}`, "eyebrow"), element("h3", "The outcome to measure"), element("p", decision.primary_metric, "decision-metric"));
    const unknowns = element("ul");
    decision.unknowns.forEach(note => unknowns.append(element("li", note)));
    if (unknowns.childElementCount) section.append(unknowns);
    (decision.measurement_notes || []).forEach(note => section.append(element("p", note, "priority-evidence")));
    output.append(section);
  }
  if (report.strengths?.length) {
    const section = element("section", null, "creator-section");
    const list = element("ul", null, "strengths-list");
    report.strengths.slice(0, 3).forEach(strength => list.append(element("li", strength)));
    section.append(element("h3", isDraft ? "What works already" : "What to carry forward"), list);
    output.append(section);
  }
  if (report.priorities?.length) {
    const section = element("section", null, "creator-section");
    const list = element("ol", null, "priority-list");
    section.append(element("h3", isDraft ? "Your most useful edits" : "Your next moves"), list);
    report.priorities.slice(0, 3).forEach(priority => {
      const item = element("li", null, "creator-priority");
      item.append(element("h4", priority.title), element("p", priority.action, "priority-action"));
      if (priority.why) item.append(element("p", priority.why, "priority-why"));
      if (priority.evidence) {
        const label = priority.confidence === "observed" ? "What we found: " : priority.confidence === "limited" ? "What to check: " : "Based on: ";
        item.append(element("p", `${label}${priority.evidence}`, "priority-evidence"));
      }
      if (priority.sources?.length) {
        const sources = element("div", null, "priority-sources");
        priority.sources.forEach(source => {
          const link = element("a", source.title);
          if (isTrustedSource(source.url)) { link.href = source.url; link.target = "_blank"; link.rel = "noopener noreferrer"; sources.append(link); }
        });
        item.append(sources);
      }
      if (Number.isFinite(priority.start_seconds)) {
        const range = `${timestamp(priority.start_seconds)}${Number.isFinite(priority.end_seconds) && priority.end_seconds > priority.start_seconds ? `–${timestamp(priority.end_seconds)}` : ""}`;
        if (isDraft) {
          const seek = element("button", `See ${range} in your draft`, "timestamp-link");
          seek.type = "button";
          seek.addEventListener("click", () => {
            const preview = $("#video-preview");
            if (!preview.getAttribute("src")) return;
            preview.currentTime = priority.start_seconds;
            preview.focus({ preventScroll: true });
            preview.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
          });
          item.append(seek);
        } else item.append(element("p", `Video moment: ${range}`, "priority-evidence"));
      }
      list.append(item);
    });
    output.append(section);
  }
  if (report.opening_idea || report.caption_idea) {
    const section = element("section", null, "creator-section idea-section");
    section.append(element("h3", "Ideas to make your own"));
    if (report.opening_idea) section.append(element("h4", "Try this opening"), element("p", report.opening_idea, "creator-idea"));
    if (report.caption_idea) section.append(element("h4", "Caption idea"), element("p", report.caption_idea, "creator-idea"));
    output.append(section);
  }
  if (report.next_test?.change) {
    const experiment = element("section", null, "creator-section next-test");
    experiment.append(element("h3", "One test for your next post"), element("p", report.next_test.change, "priority-action"));
    if (report.next_test.watch) experiment.append(element("p", `Watch: ${report.next_test.watch}`));
    if (report.next_test.success_signal) experiment.append(element("p", `Look for: ${report.next_test.success_signal}`, "priority-evidence"));
    output.append(experiment);
  }
  if (report.caution) output.append(footnote(report.caution));
  const aiStatuses = {
    complete: "Includes Gemini advice. Suggested changes are ideas to test.",
    not_requested: `Based on analytics. Include Gemini for ${isDraft ? "feedback on the content itself" : "an interpretation of the available performance data"}.`,
    not_configured: "AI advice is not configured. This report uses the available analytics.",
    needs_snapshot: "Add your recorded counts to get a performance review. No AI request was made.",
    auth_required: "Please sign in again to continue with this request.",
    pending: "An AI review is already in progress. Your standard analytics are ready.",
    busy: "AI review is busy. Your standard analytics are ready.",
    budget_exhausted: "Today's AI review limit has been reached. Your standard analytics are ready.",
    storage_full: "AI review is temporarily unavailable. Your standard analytics are ready.",
    state_unavailable: "AI review is temporarily unavailable. Your standard analytics are ready.",
    failed: "AI review did not finish. Your standard analytics are ready; see the review notes for details.",
  };
  if (aiStatuses[report.ai_status]) output.append(element("p", aiStatuses[report.ai_status], "review-status"));
}

$("#benchmark-form").addEventListener("submit", event => runForm(event, commerceGoals.has(event.currentTarget.elements.goal.value) ? "commerce-report" : "benchmark", fields => {
  if (commerceGoals.has(fields.get("goal"))) return { ...readGoal(fields), commerce_snapshot: readCommerceSnapshot(fields), video_views: fields.get("views")?.trim() ? Number(fields.get("views")) : null };
  const payload = { views: Number(fields.get("views")), age_days: Number(fields.get("age_days")), ...readGoal(fields), commerce_snapshot: readCommerceSnapshot(fields) };
  ["likes", "comments", "shares", "saves"].forEach(name => { payload[name] = fields.get(name) === "" ? null : Number(fields.get(name)); });
  return payload;
}, renderBenchmark));

function renderBenchmark(result, output) {
  if (result.creator_report) { renderCreatorReport(result.creator_report, output); return; }
  const rates = Object.entries(result.engagement_rates || {}).filter(([, value]) => value != null);
  const headline = result.age_adjusted_viral == null ? "There isn't a reliable reach comparison yet." : result.age_adjusted_viral ? "Your reach stands out for this video's age." : "Your reach is below the high-reach reference.";
  const summary = result.age_adjusted_viral == null ? `${format(result.views)} views recorded. There are too few historical posts of this age for a reliable reach verdict; you can still track audience response.` : `${format(result.views)} views compared with historical posts of a similar age. Use the audience response below to choose what to test next.`;
  renderCreatorReport({ mode: "published", headline, summary, metrics: [{ label: "Views so far", value: format(result.views), meaning: "A snapshot of reach, not a final outcome.", tone: "neutral" }, ...rates.slice(0, 3).map(([key, value]) => ({ label: key.replace("_per_view", "").replace(/^./, letter => letter.toUpperCase()), value: `${format(value * 100, 2)}%`, meaning: "Of views resulted in this action.", tone: "neutral" }))], next_test: { change: "Keep your topic consistent and test one new opening on your next post.", watch: "Views and the action that matters most to you, at the same video age.", success_signal: "More response per view across several comparable posts." }, caution: result.interpretation }, output);
  const details = disclosure("Full snapshot and comparison");
  if (rates.length) details.append(table(["Audience action", "Per 100 views"], rates.map(([key, value]) => [key.replace("_per_view", "").replace(/^./, letter => letter.toUpperCase()), format(value * 100, 2)]), "Audience actions per hundred views"));
  details.append(element("p", `Historical age group: ${result.age_band}. High-reach reference: ${format(result.view_cutoff)} views, using ${format(result.reference_rows)} training posts.`, "result-meta"));
  output.append(details);
}

function readPublication(fields) {
  return {
    caption: fields.get("caption") || "",
    challenges: (fields.get("challenges") || "").split(",").map(value => value.trim().replace(/^#/, "")).filter(Boolean),
    scheduled_at: new Date(fields.get("scheduled_at")).toISOString(),
    ...readGoal(fields),
    music_duration: fields.get("music_duration") ? Number(fields.get("music_duration")) : null,
    music_original: fields.get("music_original") || "unknown",
    poi_category: fields.get("poi_category") || null, poi_type: fields.get("poi_type") || null,
  };
}

function readSnapshot(fields) {
  const snapshot = { views: Number(fields.get("views")), age_days: Number(fields.get("age_days")) };
  ["likes", "comments", "shares", "saves"].forEach(name => { snapshot[name] = fields.get(name) === "" ? null : Number(fields.get(name)); });
  return snapshot;
}

$("#video-form").addEventListener("submit", event => runForm(event, "video", fields => {
  const payload = new FormData();
  payload.set("video", fields.get("video"));
  payload.set("context", JSON.stringify(readPublication(fields)));
  const useGemini = fields.get("gemini") === "on";
  payload.set("include_gemini", String(useGemini));
  payload.set("consent", String(useGemini));
  return payload;
}, (result, output) => {
  if (result.creator_report) renderCreatorReport(result.creator_report, output);
  else renderPrediction(result.prediction, output);
  const details = disclosure("Measurements and review notes");
  details.append(table(["Property", "Measured value"], [
    ["Duration", `${format(result.media.duration, 2)} seconds`],
    ["Resolution", `${result.media.width} × ${result.media.height} · ${result.media.orientation}`],
    ["Audio track", result.media.has_audio ? "Present" : "Absent"],
  ], "Decoded video properties"));
  (result.local_checks || []).forEach(check => details.append(element("p", check, "result-meta")));
  const review = result.creative_review;
  if (review?.reuse_notice) details.append(element("p", review.reuse_notice, "result-meta"));
  if (review?.status === "complete") {
    if (!result.creator_report) {
      details.append(element("p", review.summary, "result-description"));
      (review.observations || []).forEach(observation => {
        const finding = element("div", null, "video-observation");
        finding.append(element("h4", `${format(observation.start_seconds, 1)}–${format(observation.end_seconds, 1)}s · ${observation.aspect}`), element("p", observation.evidence), element("p", `Suggested edit: ${observation.suggestion}`));
        details.append(finding);
      });
    }
    const limits = element("ul"); (review.limitations || []).forEach(note => limits.append(element("li", note))); details.append(limits);
    details.append(element("p", `Creative review by ${review.model}. Suggestions are hypotheses to test.`, "result-meta"));
  } else if (review?.message) {
    details.append(element("p", review.message, "result-meta"));
  }
  output.append(details);
  if (review?.cleanup_notice) output.append(element("p", review.cleanup_notice, "result-warning"));
  if (result.prediction) output.append(predictionDetails(result.prediction));
}));

$("#link-form").addEventListener("submit", event => runForm(event, "inspect-link", fields => ({
  url: fields.get("url"), snapshot: fields.get("use_snapshot") === "on" ? readSnapshot(fields) : null,
  include_gemini: fields.get("gemini") === "on", consent: fields.get("gemini") === "on",
  ...readGoal(fields), commerce_snapshot: readCommerceSnapshot(fields),
}), (result, output) => {
  const inspection = result.inspection;
  if (result.creator_report) renderCreatorReport(result.creator_report, output);
  else if (result.comparison) renderBenchmark(result.comparison, output);
  else output.replaceChildren(resultHeading("TIKTOK LINK", "Counts needed"), element("h2", "Add a snapshot to finish the comparison."));
  const details = disclosure("Post details and data sources");
  if (inspection.title) details.append(element("p", inspection.title, "inspected-caption"));
  if (inspection.author) details.append(element("p", `Creator: ${inspection.author}`, "result-meta"));
  const sourceNames = { tiktok_display_api: "Connected TikTok account", tiktok_public_page: "TikTok public page", tiktok_oembed: "TikTok oEmbed (preview metadata)", unavailable: "No public details retrieved", user_supplied: "Your recorded snapshot", user_supplied_link: "Your link (live retrieval skipped)" };
  details.append(element("p", `Metadata: ${sourceNames[inspection.source] || inspection.source}. Comparison: ${sourceNames[result.snapshot_source] || result.snapshot_source}.`, "result-meta"));
  if (Object.values(inspection.counts).some(value => value != null)) details.append(table(["Retrieved metric", "Count"], Object.entries(inspection.counts).map(([key, value]) => [key, format(value)]), "Retrieved TikTok counts"));
  if (inspection.source !== "user_supplied_link") details.append(element("p", `Retrieved ${new Date(inspection.observed_at).toLocaleString()}. Cached responses retain this observation time.`, "result-meta"));
  const visit = element("a", "Open the post on TikTok ↗", "post-link");
  try { const url = new URL(inspection.url); if (url.protocol === "https:" && (url.hostname === "tiktok.com" || url.hostname.endsWith(".tiktok.com"))) visit.href = url.href; } catch { /* An invalid returned URL is not made navigable. */ }
  visit.target = "_blank"; visit.rel = "noopener noreferrer"; output.append(visit);
  if (inspection.warnings.length) { const list = element("ul"); inspection.warnings.forEach(warning => list.append(element("li", warning))); details.append(list); }
  if (result.ai_interpretation?.message) details.append(element("p", result.ai_interpretation.message, "result-meta"));
  if (!result.comparison) {
    const manual = element("button", "Enter my snapshot", "secondary-button"); manual.type = "button";
    manual.addEventListener("click", () => {
      $("#link-snapshot-details").open = true;
      $("#link-use-snapshot").checked = true;
      syncManualSnapshot();
      const form = $("#link-form");
      Object.entries(inspection.counts).forEach(([key, value]) => { if (value != null && form.elements[key] && !form.elements[key].value) form.elements[key].value = value; });
      if (inspection.age_days != null && !form.elements.age_days.value) form.elements.age_days.value = inspection.age_days.toFixed(3);
      $("#link-views").focus();
    });
    output.append(manual);
  }
  output.append(details);
}));

function syncManualSnapshot() {
  const required = $("#link-use-snapshot").checked;
  $("#link-views").required = required;
  $("#link-age-days").required = required;
}
$("#link-use-snapshot").addEventListener("change", syncManualSnapshot);

let previewUrl;
let uploadLimit = 50 * 1048576;
$("#video-file").addEventListener("change", () => {
  const input = $("#video-file"), file = input.files[0], preview = $("#video-preview");
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  input.setCustomValidity(file && file.size > uploadLimit ? "Choose a video no larger than 50 MiB." : "");
  preview.classList.toggle("hidden", !file || file.size > uploadLimit);
  if (file && file.size <= uploadLimit) { previewUrl = URL.createObjectURL(file); preview.src = previewUrl; }
  else { preview.removeAttribute("src"); preview.load(); }
});
window.addEventListener("beforeunload", () => { if (previewUrl) URL.revokeObjectURL(previewUrl); });

async function loadCapabilities() {
  const controls = [$("#video-gemini"), $("#link-gemini")];
  const statuses = [$("#gemini-status"), $("#link-gemini-status")];
  try {
    const capabilities = await request("/api/capabilities");
    uploadLimit = capabilities.max_upload_bytes;
    // This is an explicit consent control. Keep it operable even when the provider
    // is unavailable; capability messaging explains that no provider call can run.
    controls.forEach(control => { control.disabled = false; });
    const status = !capabilities.gemini_configured || !capabilities.gemini_auth_configured ? "AI advice is currently unavailable. Your standard analysis still works." : "AI advice is available when you choose it. Saved results may be reused.";
    statuses.forEach(node => { node.textContent = status; });
  } catch {
    statuses.forEach(node => { node.textContent = "AI availability could not be checked. You can still run the standard analysis."; });
  }
}
loadCapabilities();

async function loadAccount() {
  const panel = $("#account-panel");
  if (!panel) return;
  try {
    const account = await request("/api/session");
    if (account.authenticated) {
      $("#account-provider").textContent = account.provider === "google" ? "Google" : "TikTok";
      panel.classList.remove("hidden");
    }
  } catch {
    // A signed-in workspace remains usable if this optional label cannot load.
  }
}
loadAccount();

const dateInput = $("[name=scheduled_at]");
const localNow = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
if (!dateInput.value) dateInput.value = localNow;
$("#video-scheduled-at").value = localNow;
function updateCaptionCount() { $("#caption-count").textContent = `${format($("#caption").value.length)} / 10,000`; }
$("#caption").addEventListener("input", updateCaptionCount);
const hashtagInput = $("#challenges");
function validateHashtags() {
  const tags = hashtagInput.value.split(",").map(value => value.trim().replace(/^#/, "")).filter(Boolean);
  hashtagInput.setCustomValidity(tags.length > 50 ? "Use up to 50 comma-separated hashtags." : tags.some(tag => tag.length > 100) ? "Each hashtag must be 100 characters or fewer." : "");
}
hashtagInput.addEventListener("input", validateHashtags);
$("#video-challenges").addEventListener("input", event => {
  const tags = event.target.value.split(",").map(value => value.trim().replace(/^#/, "")).filter(Boolean);
  event.target.setCustomValidity(tags.length > 50 ? "Use up to 50 comma-separated hashtags." : tags.some(tag => tag.length > 100) ? "Each hashtag must be 100 characters or fewer." : "");
});
$("#example").addEventListener("click", () => {
  const form = $("#predict-form");
  const example = { caption: "A quick recipe for busy evenings. What would you add?", duration: "30", challenges: "cooking, recipe", music_duration: "45", music_original: "original", poi_category: "Food and Drink", poi_type: "" };
  Object.entries(example).forEach(([key, value]) => { form.elements[key].value = value; });
  updateCaptionCount();
  validateHashtags();
  updateResultState(form, $("#predict-result"));
});
["predict", "benchmark", "video", "link"].forEach(name => {
  const form = $(`#${name}-form`);
  form.addEventListener("input", () => updateResultState(form, $(`#${name}-result`)));
  form.addEventListener("change", () => updateResultState(form, $(`#${name}-result`)));
  // Reveal invalid optional controls before the browser tries to focus them.
  form.addEventListener("invalid", event => { const details = event.target.closest("details"); if (details) details.open = true; }, true);
});
updateCaptionCount();

async function loadModel() {
  $("#status-text").textContent = "Connecting";
  $("#status").removeAttribute("data-state");
  try {
    const metadata = await request("/api/model");
    $("#status-text").textContent = "Model ready";
    $("#status").dataset.state = "ready";
    $("#service-error").classList.add("hidden");
  } catch (error) {
    $("#status-text").textContent = "Model unavailable";
    $("#status").dataset.state = "error";
    const notice = $("#service-error");
    const retry = element("button", "Retry connection", "secondary-button");
    retry.type = "button";
    retry.addEventListener("click", loadModel);
    notice.replaceChildren(element("p", error.message), retry);
    notice.classList.remove("hidden");
  }
}
loadModel();

// Goals come before inputs: the selected outcome determines the briefing and report.
const commerceGoals = new Set(['product_promotion', 'affiliate', 'seller']);
const goalChoices = [['reach', 'Reach new viewers'], ['engagement', 'Start a conversation'], ['saves', 'Earn saves'], ['shares', 'Earn shares'], ['product_promotion', 'Promote a product'], ['affiliate', 'Earn TikTok affiliate commission'], ['seller', 'Sell through TikTok Shop']];
function readGoal(fields) {
  const goal = fields.get('goal') || 'reach';
  const commerce = commerceGoals.has(goal) ? Object.fromEntries(['market', 'language', 'product_name', 'category', 'benefit', 'buyer_objection', 'offer', 'destination'].map(key => [key, fields.get(`commerce_${key}`) || ''])) : null;
  return { goal, audience: fields.get('audience') || '', commerce };
}
function readCommerceSnapshot(fields) {
  if (!commerceGoals.has(fields.get('goal'))) return null;
  const keys = ['product_impressions', 'product_clicks', 'orders', 'gross_revenue', 'commission_earned', 'ad_spend'];
  if (!keys.some(key => fields.get(`shop_${key}`)?.trim())) return null;
  const values = Object.fromEntries(keys.map(key => [key, fields.get(`shop_${key}`)?.trim() ? Number(fields.get(`shop_${key}`)) : null]));
  return { ...values, currency: fields.get('shop_currency') || 'PHP', attribution: fields.get('shop_attribution') || 'unknown', reporting_window: fields.get('shop_reporting_window') || '' };
}
function commerceField(formId, name, label, { choices, placeholder = '', type = 'text', maxLength = 300, required = false } = {}) {
  const field = element('div', null, 'field');
  const id = `${formId}-${name}`;
  const caption = element('label', label); caption.htmlFor = id;
  const input = element(choices ? 'select' : 'input'); input.id = id; input.name = name;
  if (choices) choices.forEach(([value, text]) => { const option = element('option', text); option.value = value; input.append(option); });
  else { input.type = type; input.placeholder = placeholder; input.maxLength = maxLength; if (type === 'number') { input.min = '0'; input.max = '1000000000000'; input.step = /revenue|commission|spend/.test(name) ? 'any' : '1'; } }
  input.dataset.commerceRequired = String(required);
  field.append(caption, input);
  return field;
}
function installGoalBrief(formId, published = false) {
  const form = $(`#${formId}-form`), body = $('.form-body', form);
  if (formId === 'benchmark') form.elements.views.addEventListener('input', () => { form.elements.views.dataset.userEdited = 'true'; });
  let goal = $('[name=goal]', form);
  if (!goal) {
    const wrapper = element('div', null, 'field');
    const label = element('label', 'What should this post achieve?'); label.htmlFor = `${formId}-goal`;
    goal = element('select'); goal.id = label.htmlFor; goal.name = 'goal';
    wrapper.append(label, goal); body.prepend(wrapper);
  }
  goal.replaceChildren(...goalChoices.map(([value, label]) => { const option = element('option', label); option.value = value; return option; }));
  const goalField = goal.closest('.field');
  body.prepend(goalField);
  const brief = element('fieldset', null, 'commerce-brief hidden');
  brief.append(element('legend', 'The product and buyer'));
  const marketRow = element('div', null, 'form-grid');
  marketRow.append(commerceField(formId, 'commerce_market', 'Target market', { choices: [['PH', 'Philippines'], ['global', 'Global'], ['TW', 'Taiwan']] }), commerceField(formId, 'commerce_language', 'AI advice language', { choices: [['Taglish', 'Taglish'], ['Filipino', 'Filipino'], ['English', 'English'], ['Traditional Chinese', 'Traditional Chinese']] }));
  brief.append(marketRow,
    commerceField(formId, 'commerce_product_name', 'Product name', { placeholder: 'e.g. Insulated lunch bag', maxLength: 160, required: true }),
    commerceField(formId, 'commerce_benefit', 'One benefit you can demonstrate', { placeholder: 'e.g. Keeps lunch cool during a commute', required: true }),
    commerceField(formId, 'commerce_buyer_objection', 'What might stop someone buying?', { placeholder: 'e.g. Will my food containers fit?' }));
  const extra = disclosure('Offer and shopping destination', 'optional-details');
  const extraBody = element('div', null, 'disclosure-body');
  extraBody.append(commerceField(formId, 'commerce_category', 'Product category', { placeholder: 'e.g. Home & living', maxLength: 100 }), commerceField(formId, 'commerce_offer', 'Verified offer or limitation', { placeholder: 'Price, delivery or a limitation to state accurately' }), commerceField(formId, 'commerce_destination', 'Where should the viewer go?', { choices: [['product_anchor', 'Attached product link'], ['shop', 'My shop'], ['website', 'My website'], ['profile', 'My profile']] }));
  extra.append(extraBody); brief.append(extra);
  if (published) {
    const counts = disclosure('Product clicks, orders and earnings', 'optional-details commerce-counts');
    counts.open = true;
    counts.append(element('p', 'Use your authorized Shop / affiliate analytics for the same post, product and reporting window. Leave unavailable values blank.', 'field-help'));
    const grid = element('div', null, 'form-grid');
    [['product_impressions', 'Product impressions'], ['product_clicks', 'Product clicks'], ['orders', 'Attributed orders'], ['gross_revenue', 'Recorded GMV'], ['commission_earned', 'Actual commission'], ['ad_spend', 'Ad spend']].forEach(([key, label]) => grid.append(commerceField(formId, `shop_${key}`, label, { type: 'number', placeholder: 'Unknown' })));
    counts.append(grid, commerceField(formId, 'shop_currency', 'Currency', { choices: [['PHP', 'PHP · Philippine peso'], ['USD', 'USD · US dollar'], ['TWD', 'TWD · Taiwan dollar']] }), commerceField(formId, 'shop_attribution', 'Traffic included in these counts', { choices: [['unknown', 'Not specified'], ['organic', 'Organic only'], ['paid', 'Paid only'], ['mixed', 'Paid + organic / GMV Max']] }), commerceField(formId, 'shop_reporting_window', 'Reporting window', { placeholder: 'e.g. First 7 days; click-attributed orders', maxLength: 100 }));
    brief.append(counts);
  }
  goalField.after(brief);
  const hint = element('p', null, 'goal-hint'); goalField.append(hint);
  const sync = () => {
    const commercial = commerceGoals.has(goal.value);
    brief.classList.toggle('hidden', !commercial);
    brief.disabled = !commercial;
    brief.querySelectorAll('[data-commerce-required]').forEach(input => { input.required = commercial && input.dataset.commerceRequired === 'true'; });
    if (formId === 'benchmark') {
      form.elements.views.required = !commercial;
      form.elements.age_days.required = !commercial;
      form.elements.age_days.closest('.field').classList.toggle('hidden', commercial);
      if (commercial && !form.dataset.commerceVisited) { if (!form.elements.views.dataset.userEdited) form.elements.views.value = ''; form.dataset.commerceVisited = 'true'; }
      $('.form-intro', form).textContent = commercial ? 'Use Shop or affiliate counts from one reporting window. Recorded video views are optional.' : 'Use views and age recorded at the same moment.';
      $('.card-header h2', form).textContent = commercial ? 'Your product analytics' : 'Your video snapshot';
      $('label[for=views]', form).textContent = commercial ? 'Recorded video views · optional' : 'Total views';
    }
    hint.textContent = ({ product_promotion: 'Focus: product interest and a clear next step.', affiliate: 'Focus: product interest, attributed orders and actual commission.', seller: 'Focus: orders and economics, with reach as supporting context.' })[goal.value] || 'Choose one outcome so the review can prioritize a useful experiment.';
    const label = $('.button-label', form);
    if (label && !$('button[type=submit]', form).disabled) label.textContent = commercial ? published ? 'Analyze my product performance' : 'Review my product video' : formId === 'video' ? 'Review my draft' : formId === 'link' ? 'Review this post' : 'Compare performance';
  };
  goal.addEventListener('change', sync); sync();
}
installGoalBrief('video');
installGoalBrief('link', true);
installGoalBrief('benchmark', true);

let trendItems = [];
let trendLoading = false;
let trendFilterType = 'all';

function parseSearchVolume(volStr) {
  if (!volStr) return 0;
  const match = String(volStr).toUpperCase().replace(/,/g, '').match(/([\d.]+)\s*([KM]?)/);
  if (!match) return 0;
  const num = parseFloat(match[1]);
  if (match[2] === 'M') return num * 1000000;
  if (match[2] === 'K') return num * 1000;
  return num || 0;
}

function analyzeTrendItem(item, rank, total) {
  const volumeNum = parseSearchVolume(item.search_volume);

  // High Trend (Green): High search volume or top third of ranked items
  // Cooling / Not Trending (Red): Low volume (< 10K) or lower half of list
  let trendTone = 'high';
  let trendLabel = 'High Trend';
  let trendSymbol = '▲';

  if (volumeNum >= 50000 || (rank <= Math.max(3, Math.ceil(total * 0.35)) && volumeNum >= 10000)) {
    trendTone = 'high';
    trendLabel = 'High Trend';
    trendSymbol = '▲';
  } else if (volumeNum <= 5000 || rank > Math.ceil(total * 0.60) || !volumeNum) {
    trendTone = 'cooling';
    trendLabel = 'Cooling Trend';
    trendSymbol = '▼';
  } else {
    trendTone = 'steady';
    trendLabel = 'Steady';
    trendSymbol = '●';
  }

  // Potential Content Gap identification
  const title = (item.title || '').trim();
  const titleLower = title.toLowerCase();
  let gapClass = 'gap-high';
  let gapTier = 'High Opportunity';
  let gapType = 'First-Mover Gap';
  let gapAngle = 'Instant Context & Hook';
  let gapDetail = 'High search velocity with low saturation. Hook viewers in first 3s with a direct answer before competition surges.';

  if (trendTone === 'high') {
    gapClass = 'gap-high';
    gapTier = 'High Opportunity';
    gapType = 'First-Mover Gap';
    gapAngle = 'Explainer & Direct Hook';
    gapDetail = 'Rapid search surge with high viewer curiosity. Deliver a clear 3-second hook answering "What happened?"';
  } else if (titleLower.includes('how') || titleLower.includes('recipe') || titleLower.includes('tips') || titleLower.includes('guide') || titleLower.includes('routine')) {
    gapClass = 'gap-high';
    gapTier = 'Tutorial Gap';
    gapType = 'Actionable How-To';
    gapAngle = 'Step-by-Step Demonstration';
    gapDetail = 'Strong search intent for concrete execution. Audiences seek practical demonstration rather than high-level commentary.';
  } else if (titleLower.includes('vs') || titleLower.includes('versus') || titleLower.includes('review') || titleLower.includes('price') || titleLower.includes('worth') || titleLower.includes('buy')) {
    gapClass = 'gap-high';
    gapTier = 'Comparison Gap';
    gapType = 'Decision Support';
    gapAngle = 'Side-by-Side Verdict';
    gapDetail = 'Viewers are deciding or comparing options. Provide an honest breakdown of pros, cons, and a definitive verdict.';
  } else if (trendTone === 'cooling') {
    gapClass = 'gap-niche';
    gapTier = 'Niche Angle';
    gapType = 'Contrarian Take';
    gapAngle = 'Unexplored Perspective';
    gapDetail = 'Mainstream interest has cooled. Attract remaining dedicated viewers with a fresh, counter-intuitive angle.';
  } else {
    gapClass = 'gap-moderate';
    gapTier = 'Moderate Gap';
    gapType = 'Local Relatable Angle';
    gapAngle = 'Philippine Cultural Context';
    gapDetail = 'Connect the topic to everyday Philippine life, community experiences, or relatable personal reactions.';
  }

  return {
    ...item,
    rank,
    volumeNum,
    trendTone,
    trendLabel,
    trendSymbol,
    gapClass,
    gapTier,
    gapType,
    gapAngle,
    gapDetail
  };
}

function renderTrends() {
  const target = $("#trend-list");
  if (!target) return;
  const filter = ($("#trend-filter")?.value || "").trim().toLocaleLowerCase();
  target.replaceChildren();

  // Sort topics by search volume descending, then preserve original feed order
  const sorted = [...trendItems].sort((a, b) => {
    const volA = parseSearchVolume(a.search_volume);
    const volB = parseSearchVolume(b.search_volume);
    return volB - volA;
  });

  const total = sorted.length;
  const analyzedList = sorted.map((item, idx) => analyzeTrendItem(item, idx + 1, total));

  // Update KPI counters
  const highCount = analyzedList.filter(item => item.trendTone === 'high').length;
  const coolingCount = analyzedList.filter(item => item.trendTone === 'cooling').length;
  const gapCount = analyzedList.filter(item => item.gapClass === 'gap-high').length;

  const kpiTotal = $("#kpi-total-topics");
  if (kpiTotal) kpiTotal.textContent = String(total);
  const kpiHigh = $("#kpi-high-trends");
  if (kpiHigh) kpiHigh.textContent = String(highCount);
  const kpiCooling = $("#kpi-cooling-trends");
  if (kpiCooling) kpiCooling.textContent = String(coolingCount);
  const kpiGap = $("#kpi-gap-topics");
  if (kpiGap) kpiGap.textContent = String(gapCount);

  // Apply search query and status filters
  const matches = analyzedList.filter(item => {
    const textMatch = !filter || item.title.toLocaleLowerCase().includes(filter);
    if (!textMatch) return false;
    if (trendFilterType === 'high') return item.trendTone === 'high';
    if (trendFilterType === 'cooling') return item.trendTone === 'cooling';
    if (trendFilterType === 'gap') return item.gapClass === 'gap-high';
    return true;
  });

  if (!matches.length) {
    const emptyState = element('div', null, 'trend-empty-state');
    emptyState.append(
      element('h3', 'No topics match this filter'),
      element('p', trendItems.length ? 'Try choosing a different status filter or clearing your search keywords.' : 'No live topics available yet. The server will retry automatically.')
    );
    target.append(emptyState);
    return;
  }

  // Build modern analytical leaderboard list
  const feedList = element('ol', null, 'trend-feed');
  feedList.setAttribute('role', 'list');
  feedList.setAttribute('aria-label', 'Ranked trending topics and content gap analysis');

  matches.forEach(item => {
    const cardItem = element('li', null, 'trend-card-item');

    // 1. Main Header Row
    const cardMain = element('div', null, 'trend-card-main');

    // Rank Badge (#1, #2, #3, etc.)
    const rankBadge = element('span', `#${item.rank}`, `trend-rank-badge${item.rank <= 3 ? ` rank-${item.rank}` : ''}`);
    rankBadge.setAttribute('aria-label', `Ranked ${item.rank}`);

    // Topic & Metadata Block
    const infoBlock = element('div', null, 'trend-info-block');

    const titleRow = element('div', null, 'trend-title-row');
    const titleLink = element('a', item.title, 'trend-title');
    try {
      const url = new URL(item.url);
      if (url.protocol === 'https:' && url.hostname === 'trends.google.com') {
        titleLink.href = url.href;
        titleLink.target = '_blank';
        titleLink.rel = 'noopener noreferrer';
        titleLink.title = 'Explore topic on Google Trends Philippines (opens in new tab)';
      }
    } catch { /* keep default */ }

    // External link SVG arrow
    const extSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    extSvg.setAttribute('class', 'icon trend-ext-icon');
    extSvg.setAttribute('aria-hidden', 'true');
    const extUse = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    extUse.setAttribute('href', '#icon-arrow');
    extSvg.append(extUse);
    titleLink.append(extSvg);
    titleRow.append(titleLink);

    // Metadata Row (Momentum + Volume + Geo/Date)
    const metaRow = element('div', null, 'trend-meta-row');
    const momentumPill = element('span', `${item.trendSymbol} ${item.trendLabel}`, `trend-momentum-pill trend-momentum-${item.trendTone}`);
    const volPill = element('span', `${item.search_volume || 'Low'} searches`, 'trend-vol-pill');
    const dateStr = item.published_at ? new Date(item.published_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : 'Recent';
    const geoPill = element('span', `PH Search · Started ${dateStr}`, 'trend-geo-pill');
    metaRow.append(momentumPill, volPill, geoPill);

    infoBlock.append(titleRow, metaRow);

    // Action CTA Button
    const actionBlock = element('div', null, 'trend-action-block');
    const useBtn = element('button', null, 'trend-use-topic-btn');
    useBtn.type = 'button';
    useBtn.append(element('span', 'Use as draft topic'));
    const arrowSvg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    arrowSvg.setAttribute('class', 'icon arrow-icon');
    arrowSvg.setAttribute('aria-hidden', 'true');
    const arrowUse = document.createElementNS('http://www.w3.org/2000/svg', 'use');
    arrowUse.setAttribute('href', '#icon-arrow');
    arrowSvg.append(arrowUse);
    useBtn.append(arrowSvg);

    useBtn.addEventListener('click', () => {
      const captionField = $('#video-form')?.elements?.caption;
      if (captionField) {
        const draftGuide = `Topic: ${item.title}\nContent Gap Strategy (${item.gapType}): ${item.gapAngle} — ${item.gapDetail}`;
        captionField.value = captionField.value ? `${captionField.value}\n\n${draftGuide}` : draftGuide;
        selectTab('video', true);
        captionField.focus();
      }
    });
    actionBlock.append(useBtn);

    cardMain.append(rankBadge, infoBlock, actionBlock);

    // 2. Potential Content Gap Panel
    const gapPanel = element('div', null, `trend-gap-panel ${item.gapClass}`);
    const gapHeader = element('div', null, 'trend-gap-header');
    const gapChip = element('span', `✦ ${item.gapTier} · ${item.gapType}`, 'trend-gap-chip');
    const gapAudience = element('span', 'Audience Demand Insight', 'trend-gap-audience');
    gapHeader.append(gapChip, gapAudience);

    const gapDetail = element('p', item.gapDetail, 'trend-gap-detail');

    const hookBox = element('div', null, 'trend-gap-hook-box');
    const hookIcon = element('span', '💡', 'hook-icon');
    const hookContent = element('div', null, 'hook-content');
    const hookLabel = element('strong', 'Recommended Hook: ', 'hook-label');
    const hookText = element('span', item.gapAngle, 'hook-text');
    hookContent.append(hookLabel, hookText);
    hookBox.append(hookIcon, hookContent);

    gapPanel.append(gapHeader, gapDetail, hookBox);

    cardItem.append(cardMain, gapPanel);
    feedList.append(cardItem);
  });

  target.append(feedList);
}

async function loadTrends() {
  if (trendLoading || document.hidden) return;
  trendLoading = true;
  const refreshBtn = $('#trends-refresh');
  if (refreshBtn) refreshBtn.disabled = true;
  try {
    const data = await request('/api/trends');
    trendItems = data.topics || [];
    const fetched = data.fetched_at ? new Date(data.fetched_at).toLocaleString() : 'not yet fetched';
    const statusNode = $('#trends-status');
    if (statusNode) {
      statusNode.textContent = `${data.status === 'fresh' ? 'Live feed' : data.status === 'stale' ? 'Saved feed · refresh failed' : 'Feed unavailable'} · last successful fetch: ${fetched}. ${data.message || 'Next server update within ten minutes.'}`;
    }
    renderTrends();
  } catch (error) {
    const statusNode = $('#trends-status');
    if (statusNode) statusNode.textContent = error.message;
  } finally {
    trendLoading = false;
    if (refreshBtn) refreshBtn.disabled = false;
  }
}

$('#trend-filter')?.addEventListener('input', renderTrends);
$('#trends-refresh')?.addEventListener('click', loadTrends);

document.querySelectorAll('[data-trend-filter]').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('[data-trend-filter]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    trendFilterType = btn.dataset.trendFilter || 'all';
    renderTrends();
  });
});

document.addEventListener('visibilitychange', () => { if (!document.hidden) loadTrends(); });
loadTrends();
setInterval(loadTrends, 60000);
