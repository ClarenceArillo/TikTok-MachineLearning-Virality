const $ = (selector, parent = document) => parent.querySelector(selector);
const format = (value, digits = 0) => value == null ? "Unavailable" : Number(value).toLocaleString(undefined, { maximumFractionDigits: digits });
const pages = {
  trends: { title: "Trending topics", eyebrow: "CONTENT DISCOVERY", heading: "Start with a timely topic.", description: "Find search trends in the Philippines or Taiwan and bring a relevant topic into your draft." },
  predict: { title: "Quick estimate", eyebrow: "BEFORE YOU POST", heading: "Get an early sense of potential.", description: "Only have an idea? Check its planned details, or upload a draft for specific editing feedback." },
  video: { title: "Improve a draft", eyebrow: "BEFORE YOU POST", heading: "Build your video around the goal.", description: "Choose an audience or commerce goal. Review the draft, understand the evidence, and leave with one test to run." },
  link: { title: "Review a TikTok post", eyebrow: "AFTER YOU POST", heading: "Choose your next test from the data.", description: "Review reach and viewer response, or follow product interest through clicks, orders and earnings." },
  benchmark: { title: "Analyze my numbers", eyebrow: "YOUR RECORDED ANALYTICS", heading: "See how your post is growing.", description: "Track views over time, compare audience response and check where viewers take the next step." },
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
function trustedLink(title, value) {
  const domains = ["trends.google.com", "www.tiktok.com", "ads.tiktok.com", "newsroom.tiktok.com", "seller-ph.tiktok.com", "www.cmu.edu", "journals.sagepub.com"];
  if (!value) return null;
  let url;
  try { url = new URL(value); } catch { return null; }
  if (url.protocol !== "https:" || url.port || url.username || url.password || !domains.includes(url.hostname)) return null;
  const link = element("a", title);
  link.href = url.href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

function recommendationSources(sources) {
  const container = element("div", null, "priority-sources");
  for (const source of sources || []) {
    const link = trustedLink(source.title, source.url);
    if (link) container.append(link);
  }
  return container;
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
  clearCharts(output);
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
  output.replaceChildren(resultHeading("QUICK ESTIMATE"), element("h2", "Your historical reach estimate", "creator-headline"), element("p", "This estimate uses your caption and post details to compare against a historical reach benchmark.", "creator-summary"));
  const action = element("button", "Review my video draft", "secondary-button");
  action.type = "button";
  action.addEventListener("click", () => selectTab("video", true));
  output.append(renderPredictionStatistics(result), predictionDetails(result), action);
}

function disclosure(title, className = "result-details") {
  const details = element("details", null, className);
  const summary = element("summary");
  summary.append(element("span", title), icon("chevron", "chevron"));
  details.append(summary);
  return details;
}

function predictionDetails(result) {
  const details = disclosure("Estimate scope and input notes");
  details.append(element("p", `${result.target}. Model classification threshold ${percent(result.threshold)}.`, "result-meta"));
  const warnings = element("ul");
  (result.warnings || []).forEach(warning => warnings.append(element("li", warning)));
  if (warnings.childElementCount) details.append(warnings);
  return details;
}

function renderCreativePlan(plan) {
  const section = element("section", null, "creator-section");
  const entries = element("div", null, "creative-plan");
  const titles = { hook: "Hook to test", retention: "Retention style", sales: "Sales technique", engagement: "Engagement technique" };
  for (const [name, title] of Object.entries(titles)) {
    const entry = plan[name];
    if (!entry) continue;
    const card = element("article", null, "creative-plan-card");
    card.append(element("h4", title), element("p", entry.action, "priority-action"),
      element("p", entry.rationale, "priority-why"), element("p", `Measure ${entry.watch}`, "plan-measure"));
    if (entry.evidence || entry.sources?.length) {
      const basis = disclosure("Evidence and sources");
      if (entry.evidence) basis.append(element("p", entry.evidence, "priority-evidence"));
      basis.append(recommendationSources(entry.sources));
      card.append(basis);
    }
    entries.append(card);
  }
  section.append(element("h3", "Creative plan"), entries);
  return section;
}

function matchedTrends(trendContext) {
  const details = disclosure("Timely topics for this brief");
  const list = element("ul", null, "matched-trends");
  for (const topic of trendContext.topics) {
    const link = trustedLink(topic.title, topic.url);
    if (!link) continue;
    const item = element("li");
    item.append(link, element("small", `${trendContext.market} · ${topic.source}`));
    list.append(item);
  }
  details.append(list);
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
  if (!isDraft && report.statistics) renderPublishedStatistics(report.statistics, output);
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
      if (priority.sources?.length) item.append(recommendationSources(priority.sources));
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
  if (report.creative_plan) output.append(renderCreativePlan(report.creative_plan));
  if (report.trend_context?.topics?.length) output.append(matchedTrends(report.trend_context));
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

$("#benchmark-form").addEventListener("submit", event => {
  const { elements } = event.currentTarget;
  const commerceOnly = commerceGoals.has(elements.goal.value) && (elements.age_days.value === "" || elements.views.value === "");
  runForm(event, commerceOnly ? "commerce-report" : "benchmark", fields => {
    const common = { ...readGoal(fields), ...readConsent(fields), caption: fields.get("caption") || "", commerce_snapshot: readCommerceSnapshot(fields), watch: readWatch(fields) };
    if (commerceOnly) return { ...common, video_views: optionalNumber(fields, "views") };
    return { ...common, ...readSnapshot(fields), market: readMarket(fields), prior_snapshots: readHistory(fields) };
  }, renderBenchmark);
});

function renderBenchmark(result, output) {
  if (result.creator_report) {
    renderCreatorReport(result.creator_report, output);
    if (result.benchmark_warning) output.append(footnote(result.benchmark_warning));
    const review = result.ai_interpretation;
    if (review?.reuse_notice) output.append(element("p", review.reuse_notice, "result-meta"));
    return;
  }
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
    market: readMarket(fields), trend_id: fields.get("trend_id") || null,
    music_duration: fields.get("music_duration") ? Number(fields.get("music_duration")) : null,
    music_original: fields.get("music_original") || "unknown",
    poi_category: fields.get("poi_category") || null, poi_type: fields.get("poi_type") || null,
  };
}

function readSnapshot(fields) {
  const snapshot = { views: Number(fields.get("views")), age_days: Number(fields.get("age_days")) };
  ["likes", "comments", "shares", "saves"].forEach(name => { snapshot[name] = optionalNumber(fields, name); });
  return snapshot;
}

function optionalNumber(fields, key) {
  const value = fields.get(key);
  return value?.trim() ? Number(value) : null;
}

function readHistory(fields) {
  const views = fields.getAll("prior_views");
  return fields.getAll("prior_age").map((age, index) => ({ age_days: Number(age), views: Number(views[index]) }));
}

function readWatch(fields) {
  const seconds = optionalNumber(fields, "watch_seconds");
  const completion = optionalNumber(fields, "watch_completion");
  return seconds == null && completion == null ? null : { average_watch_seconds: seconds, completion_rate: completion == null ? null : completion / 100 };
}

function readConsent(fields) {
  return fields.get("gemini") === "on" ? { include_gemini: true, consent: true } : {};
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
  if (result.prediction && result.creator_report) {
    const estimate = disclosure("Historical reach estimate");
    estimate.append(renderPredictionStatistics(result.prediction), predictionDetails(result.prediction));
    output.append(estimate);
  }
}));

$("#link-form").addEventListener("submit", event => runForm(event, "inspect-link", fields => ({
  url: fields.get("url"), snapshot: fields.get("use_snapshot") === "on" ? readSnapshot(fields) : null,
  ...readConsent(fields), ...readGoal(fields), commerce_snapshot: readCommerceSnapshot(fields),
  market: readMarket(fields), caption: fields.get("caption") || "", prior_snapshots: readHistory(fields), watch: readWatch(fields),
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
  const controls = [$("#video-gemini"), $("#link-gemini"), $("#benchmark-gemini")];
  const statuses = [$("#gemini-status"), $("#link-gemini-status"), $("#benchmark-gemini-status")];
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
const marketChoices = [['PH', 'Philippines'], ['TW', 'Taiwan'], ['global', 'Global']];
function readGoal(fields) {
  const goal = fields.get('goal') || 'reach';
  const commerce = commerceGoals.has(goal) ? Object.fromEntries(['market', 'language', 'product_name', 'category', 'benefit', 'buyer_objection', 'offer', 'destination'].map(key => [key, fields.get(`commerce_${key}`) || ''])) : null;
  return { goal, audience: fields.get('audience') || '', commerce };
}
function readMarket(fields) {
  return fields.get("commerce_market") || fields.get("market") || "PH";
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
  if (formId === 'benchmark') {
    for (const input of [form.elements.views, form.elements.age_days]) {
      input.addEventListener('input', () => { input.dataset.userEdited = 'true'; });
    }
  }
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
  marketRow.append(commerceField(formId, 'commerce_market', 'Target market', { choices: marketChoices }), commerceField(formId, 'commerce_language', 'AI advice language', { choices: [['Taglish', 'Taglish'], ['Filipino', 'Filipino'], ['English', 'English'], ['Traditional Chinese', 'Traditional Chinese']] }));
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
  const market = commerceField(formId, "market", "Target market", { choices: marketChoices });
  goalField.after(market, brief);
  const hint = element('p', null, 'goal-hint'); goalField.append(hint);
  const sync = () => {
    const commercial = commerceGoals.has(goal.value);
    market.classList.toggle("hidden", commercial);
    form.elements.market.disabled = commercial;
    brief.classList.toggle('hidden', !commercial);
    brief.disabled = !commercial;
    brief.querySelectorAll('[data-commerce-required]').forEach(input => { input.required = commercial && input.dataset.commerceRequired === 'true'; });
    if (formId === 'benchmark') {
      setLatestRequired(form);
      if (commercial && !form.dataset.commerceVisited) {
        for (const input of [form.elements.views, form.elements.age_days]) {
          if (!input.dataset.userEdited) input.value = "";
        }
        form.dataset.commerceVisited = 'true';
      }
      $('.form-intro', form).textContent = commercial ? 'Use Shop or affiliate counts from one reporting window. Add video views and age for a reach comparison.' : 'Use the latest views and age recorded at the same moment.';
      $('.card-header h2', form).textContent = commercial ? 'Your product analytics' : 'Your video snapshot';
      $('label[for=views]', form).textContent = commercial ? 'Recorded video views · optional' : 'Total views';
      $('label[for=age-days]', form).textContent = commercial ? 'Video age for reach comparison' : 'Video age';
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

function setLatestRequired(form) {
  const required = !commerceGoals.has(form.elements.goal.value) || Boolean($("[name=prior_age]", form));
  form.elements.views.required = required;
  form.elements.age_days.required = required;
}

function installPerformanceInputs(formId) {
  const form = $(`#${formId}-form`);
  const details = disclosure("Growth and watch metrics", "optional-details");
  const body = element("div", null, "disclosure-body");
  const rows = element("div", null, "history-rows");
  const add = element("button", "Add earlier reading", "secondary-button");
  let sequence = 0;
  add.type = "button";
  add.addEventListener("click", () => {
    if (rows.childElementCount >= 24) return;
    sequence++;
    const row = element("div", null, "history-row");
    const age = commerceField(`${formId}-history-${sequence}`, "prior_age", "Post age in days", { type: "number", placeholder: "0.25" });
    const views = commerceField(`${formId}-history-${sequence}`, "prior_views", "Views then", { type: "number", placeholder: "Total views" });
    const ageInput = $("input", age), viewsInput = $("input", views);
    ageInput.max = "10000";
    ageInput.step = "any";
    ageInput.required = viewsInput.required = true;
    const remove = element("button", "Remove", "secondary-button");
    remove.type = "button";
    remove.setAttribute("aria-label", "Remove this earlier reading");
    remove.addEventListener("click", () => {
      row.remove();
      add.disabled = false;
      if (formId === "benchmark") setLatestRequired(form);
      add.focus();
      updateResultState(form, $(`#${formId}-result`));
    });
    row.append(age, views, remove);
    rows.append(row);
    if (formId === "benchmark") setLatestRequired(form);
    add.disabled = rows.childElementCount >= 24;
    ageInput.focus();
    updateResultState(form, $(`#${formId}-result`));
  });
  const watch = element("div", null, "form-grid");
  const seconds = commerceField(formId, "watch_seconds", "Average watch time (seconds)", { type: "number", placeholder: "Unavailable" });
  const completion = commerceField(formId, "watch_completion", "Watched to the end (%)", { type: "number", placeholder: "Unavailable" });
  $("input", seconds).max = "86400";
  $("input", completion).max = "100";
  $("input", seconds).step = $("input", completion).step = "any";
  watch.append(seconds, completion);
  body.append(element("p", "Add earlier readings for the same post. Enter age in days, such as 0.25 for six hours.", "field-help"),
    rows, add, element("p", "Use TikTok Studio watch metrics from the same snapshot when available.", "field-help"), watch);
  details.append(body);
  const provider = $(".provider-box", form);
  provider.before(details);
  if (formId === "benchmark") {
    const context = disclosure("Caption and audience", "optional-details");
    const contextBody = element("div", null, "disclosure-body");
    const captionField = element("div", null, "field");
    const label = element("label", "Post caption");
    const caption = element("textarea");
    label.htmlFor = caption.id = "benchmark-caption";
    caption.name = "caption";
    caption.maxLength = 10000;
    caption.rows = 2;
    captionField.append(label, caption);
    contextBody.append(captionField, commerceField(formId, "audience", "Who is it for?", { maxLength: 200, placeholder: "e.g. Students cooking on a budget" }));
    context.append(contextBody);
    provider.before(context);
  }
}
installPerformanceInputs("link");
installPerformanceInputs("benchmark");

let trendFeed;
let trendRequest = 0;
let seededCaption = "";
const trendMarket = $("#trend-market");
const trendSource = $("#trend-source");
const trendSearch = $("#trend-filter");
const trendRefresh = $("#trends-refresh");
const feedTime = value => value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Time unavailable";

function useTrend(topic, market) {
  const form = $("#video-form");
  const caption = form.elements.caption;
  if (!caption.value.trim() || caption.value === seededCaption) {
    seededCaption = topic.title;
    caption.value = topic.title;
  }
  form.elements.market.value = market;
  form.elements.commerce_market.value = market;
  form.elements.trend_id.value = topic.id;
  $("#draft-topic-title").textContent = `${topic.title} · ${market}`;
  $("#draft-topic").classList.remove("hidden");
  selectTab("video", true);
  updateResultState(form, $("#video-result"));
  caption.focus();
}

$("#remove-draft-topic").addEventListener("click", () => {
  const form = $("#video-form");
  form.elements.trend_id.value = "";
  if (form.elements.caption.value === seededCaption) form.elements.caption.value = "";
  seededCaption = "";
  $("#draft-topic").classList.add("hidden");
  updateResultState(form, $("#video-result"));
  form.elements.caption.focus();
});

function renderTrends() {
  const output = $("#trend-list");
  const query = trendSearch.value.normalize("NFKC").trim().toLocaleLowerCase();
  const source = trendSource.value;
  const matches = (trendFeed?.topics || []).filter(topic => (source === "all" || topic.signal === source)
    && topic.title.normalize("NFKC").toLocaleLowerCase().includes(query));
  output.replaceChildren();
  if (!matches.length) {
    const empty = element("div", null, "card trend-empty-state");
    const approvalNeeded = source === "tiktok_hashtag" && trendFeed?.tiktok?.status === "requires_approved_access";
    empty.append(element("h3", approvalNeeded ? "TikTok hashtags need a connection" : query ? "No matching topics" : "No topics available"),
      element("p", approvalNeeded ? "Connect an approved TikTok for Business advertiser to use its hashtag rankings." :
        query ? "Try a different keyword or source." : "Check the feed status or choose another market."));
    output.append(empty);
    return;
  }

  const list = element("ul", null, "trend-feed");
  const count = element("p", `${matches.length} ${matches.length === 1 ? "topic" : "topics"}`, "trend-count");
  for (const topic of matches) {
    const card = element("li", null, "card trend-card");
    const body = element("div", null, "trend-card-body");
    const title = element("h3");
    title.append(trustedLink(topic.title, topic.url) || document.createTextNode(topic.title));
    const chips = element("div", null, "trend-signals");
    if (topic.signal === "tiktok_hashtag") {
      chips.append(element("span", `Rank ${format(topic.source_rank)} · past ${format(topic.window_days)} days`, "trend-chip"));
    } else {
      if (topic.search_volume) chips.append(element("span", `${topic.search_volume} searches`, "trend-chip"));
      const change = { higher: "Higher volume bucket", lower: "Lower volume bucket", same: "Same reported bucket" }[topic.volume_change];
      if (change) chips.append(element("span", change, "trend-chip"));
    }
    if (topic.status !== "fresh") chips.append(element("span", "Saved reading", "trend-chip"));
    const firstSeen = topic.published_at ? ` · Started ${feedTime(topic.published_at)}` : "";
    body.append(element("p", topic.source, "trend-source-label"), title, chips,
      element("p", `${trendFeed.market}${firstSeen}`, "field-help"));
    const use = element("button", "Use in draft", "secondary-button trend-use");
    use.type = "button";
    use.disabled = topic.status !== "fresh";
    use.addEventListener("click", () => useTrend(topic, trendFeed.market));
    card.append(body, use);
    if (topic.observations?.length > 1) {
      const readings = disclosure("Recent search volume readings");
      readings.append(table(["Checked at", "Volume bucket floor"], topic.observations.map(reading => [
        feedTime(reading.fetched_at), format(reading.volume_floor),
      ]), "Google Search volume readings"));
      card.append(readings);
    }
    list.append(card);
  }
  output.append(count, list);
}

async function loadTrends() {
  if (document.hidden) return;
  const requestNumber = ++trendRequest;
  const market = trendMarket.value;
  trendRefresh.disabled = true;
  const status = $("#trends-status");
  try {
    const data = await request(`/api/trends?market=${market}`);
    if (requestNumber !== trendRequest) return;
    trendFeed = data;
    const feeds = data.feeds || [];
    const messages = feeds.map(feed => feed.status === "fresh" ? `${feed.source} updated ${feedTime(feed.fetched_at)}` :
      feed.status === "stale" ? `${feed.source} last available ${feedTime(feed.fetched_at)}` :
      feed.status === "requires_approved_access" ? "TikTok hashtags awaiting Business access" : `${feed.source} unavailable`);
    status.textContent = messages.join(" · ") || "Feed unavailable";
    renderTrends();
  } catch (error) {
    if (requestNumber === trendRequest) status.textContent = error.message;
  } finally {
    if (requestNumber === trendRequest) trendRefresh.disabled = false;
  }
}

trendSearch.addEventListener("input", renderTrends);
trendSource.addEventListener("change", renderTrends);
trendMarket.addEventListener("change", () => {
  trendFeed = undefined;
  $("#trend-list").replaceChildren();
  $("#trends-status").textContent = "Loading feeds for the selected market…";
  loadTrends();
});
trendRefresh.addEventListener("click", loadTrends);
document.addEventListener("visibilitychange", () => {
  if (!$("#tab-trends").classList.contains("hidden")) loadTrends();
});
loadTrends();
setInterval(() => {
  if (!$("#tab-trends").classList.contains("hidden") && !trendRefresh.disabled) loadTrends();
}, 60000);
