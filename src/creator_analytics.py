"""Creator-facing decisions derived from frozen training references and measured inputs.

Counts describe response, not the cause of response. Reference comparisons never
feed the pre-publication predictor and never use live requests to refit the model.
"""
from bisect import bisect_left, bisect_right
import math

from src.data import AGE_EDGES, AGE_LABELS
from src.commerce import commerce_report
from src.creator_coach import default_creative_plan
from src.creator_statistics import growth_statistics
from src.schemas import CommerceContext
from src.strategies import COMMERCE_GOALS, strategy_pack


GOAL_METRICS = {
    "reach": ["shares", "saves", "comments", "likes"],
    "shares": ["shares", "comments", "saves", "likes"],
    "saves": ["saves", "shares", "comments", "likes"],
    "engagement": ["comments", "likes", "shares", "saves"],
}
METRIC_LABELS = {"likes": "Likes", "comments": "Comments", "shares": "Shares", "saves": "Saves"}
PUBLISHED_CAUTION = (
    "Historical references describe sampled TikTok posts. Growth uses repeated counts for your post. "
    "Watch metrics describe viewing behavior in your supplied reporting window."
)
DRAFT_CAUTION = (
    "The model learns from historical captions and post details, not video pixels or sound. "
    "Its signal is limited and does not predict a view count. Editing suggestions are experiments, not guarantees."
)


def _band(age_days):
    return AGE_LABELS[max(0, bisect_left(AGE_EDGES, age_days) - 1)]


def _position(value, quantiles):
    """Use honest ranges, rather than an interpolated, falsely precise percentile."""
    if not quantiles:
        return "No comparable reference", "neutral"
    if value > quantiles.get("p90", math.inf):
        return "Above most reference posts", "positive"
    if value > quantiles.get("p75", math.inf):
        return "Above the reference middle", "positive"
    if value >= quantiles.get("p25", -math.inf):
        return "Around the reference middle", "neutral"
    return "Below the reference middle", "attention"


def _action(title, why, action, evidence, confidence="suggested"):
    return {"title": title, "why": why, "action": action, "evidence": evidence, "confidence": confidence}


def _experiment(goal):
    experiments = {
        "reach": ("Make the benefit clear in the opening", "Watch time and early drop-off in TikTok Studio", "Compare retention at the same post age with a similar recent video."),
        "shares": ("Give viewers one useful idea they can send to a friend", "Shares per 1,000 views", "Compare the share rate at the same post age on a similar topic."),
        "saves": ("Turn the key takeaway into a clear checklist or step", "Saves per 1,000 views", "Compare the save rate at the same post age on a similar topic."),
        "engagement": ("End with one specific, easy-to-answer question", "Meaningful comments per 1,000 views", "Compare comment quality and rate at the same post age on a similar topic."),
    }
    change, watch, success = experiments.get(goal, experiments["reach"])
    return {"change": change, "watch": watch, "success_signal": success}


def _finish(report, facts, goal, audience, commerce=None, commerce_snapshot=None, views=None, market="PH"):
    if commerce is None and goal in COMMERCE_GOALS:
        commerce = CommerceContext(market=market)
    context = commerce.model_dump() if commerce is not None else {}
    market = context.get("market", market)
    pack = strategy_pack(goal, market)
    if goal in COMMERCE_GOALS:
        result, commerce_facts, pack = commerce_report(report["mode"], goal, audience, commerce, commerce_snapshot, views)
        report["supporting_metrics"] = report["metrics"]
        report.update(result)
        facts.update(commerce_facts)
    report["strategy_basis"] = pack
    analytics = {"mode": report["mode"], "facts": facts, "goal": goal, "audience": audience, "market": market,
                 "commerce_context": context, "strategy_policy": pack, "measurements": report.get("statistics", {})}
    if report.get("commerce_decision"):
        analytics["commerce_decision"] = report["commerce_decision"]
    report["creative_plan"] = default_creative_plan(analytics)
    return report, analytics


def published_analytics(snapshot, comparison, inspection, bundle, goal="reach", audience="", commerce=None,
                        commerce_snapshot=None, *, market="PH", prior_snapshots=(), watch=None, video_views=None):
    """Return a UI report plus a small, trusted fact set for optional interpretation."""
    report = {
        "mode": "published", "headline": "Check reach and viewer response separately",
        "summary": "Add the video's recorded views and age to understand this post's performance.",
        "metrics": [], "strengths": [], "priorities": [], "next_test": _experiment(goal),
        "caution": PUBLISHED_CAUTION, "source": "analytics",
    }
    facts = {"scope": PUBLISHED_CAUTION, "goal": goal}
    statistics = {}
    if watch is not None:
        retention = watch.model_dump(exclude_none=True)
        if retention:
            statistics["retention"] = retention
            watch_lines = []
            if watch.average_watch_seconds is not None:
                watch_lines.append(f"Average watch time: {watch.average_watch_seconds:.1f} seconds.")
            if watch.completion_rate is not None:
                watch_lines.append(f"Completion: {watch.completion_rate:.1%}.")
            facts["retention"] = "User-supplied watch metrics. " + " ".join(watch_lines)
    report["statistics"] = statistics
    source = inspection.get("snapshot_source", inspection.get("source", "user_supplied"))
    facts["provenance"] = "Counts are supplied by the user, not independently verified by TikTok." if source in {"user_supplied", "user_supplied_link"} else "Counts were retrieved from " + source.replace("_", " ") + "."
    if snapshot is None:
        report["headline"] = "The link needs recorded performance data"
        report["priorities"] = [_action(
            "Add a performance snapshot", "TikTok has not supplied usable views and post age.",
            "Enter views and days since posting. Add shares, saves and comments from TikTok Studio for useful feedback.",
            "No verified views and post age are available.", "limited")]
        return _finish(report, facts, goal, audience, commerce, commerce_snapshot, views=video_views, market=market)

    band = _band(snapshot.age_days)
    reference = (bundle.metadata.get("creator_reference") or {}) if bundle is not None else {}
    age_reference = reference.get("age_bands", {}).get(band, {})
    statistics["reach"] = {"views": snapshot.views, "age_days": snapshot.age_days, "age_band": band,
                           "reference_posts": age_reference.get("rows"), "historical_quantiles": age_reference.get("views", {})}
    statistics["engagement"] = []
    growth = growth_statistics(snapshot, prior_snapshots)
    if growth:
        statistics["growth"] = growth
        facts["growth"] = (f"{len(growth['points'])} measurements. View count changed by {growth['view_change']:+,} "
                           f"over {growth['elapsed_days']:.2g} days.")
        if growth["count_decreased"]:
            facts["growth"] += " At least one recorded count fell. Check the source or possible count corrections."
        if growth.get("projection"):
            projection = growth["projection"]
            facts["growth_scenario"] = (f"If recent rates continue, {projection['views']:,} views after "
                                        f"{projection['horizon_hours']:.1f} hours. This is a conditional scenario.")
    reach, reach_tone = _position(snapshot.views, age_reference.get("views"))
    facts["views"] = f"Recorded views: {snapshot.views:,}. {reach}."
    facts["age"] = f"Comparison age band: {band}."
    report["metrics"].append({"label": "Views", "value": f"{snapshot.views:,}", "meaning": reach, "tone": reach_tone})
    report["summary"] = f"This post has {snapshot.views:,} recorded views. {reach} for sampled posts of a similar age."
    if not age_reference.get("views"):
        report["summary"] = f"This post has {snapshot.views:,} recorded views. A detailed reference is unavailable; viewer response is still useful to track."
    if reach_tone == "positive":
        report["strengths"].append("Reach is above the middle of the historical age reference.")

    edges = reference.get("view_size_edges", [0, 1000, 10000, 100000, 1000000, None])
    labels = reference.get("view_size_labels", ["under_1k", "1k_10k", "10k_100k", "100k_1m", "1m_plus"])
    size_index = min(len(labels) - 1, max(0, bisect_right(edges[:-1], snapshot.views) - 1))
    group = reference.get("engagement_groups", {}).get(f"{band}|{labels[size_index]}")
    engagement_reference = (group or age_reference).get("engagement_per_1000", {})
    reference_scope = "similar age and view count" if group else "similar age"
    available = [name for name in GOAL_METRICS.get(goal, GOAL_METRICS["reach"]) if getattr(snapshot, name) is not None]
    weak_metrics = []
    for name in available:
        count = getattr(snapshot, name)
        label = METRIC_LABELS[name]
        rate = count / snapshot.views * 1000 if snapshot.views else None
        if rate is None:
            meaning, tone = "A rate needs views", "neutral"
        elif snapshot.views < 100:
            meaning, tone = "Too few views to judge a pattern", "neutral"
        else:
            meaning, tone = _position(rate, engagement_reference.get(name))
        facts[name] = f"{label}: {count:,}; " + (f"{rate:.2f} per 1,000 views. {meaning}. Reference: {reference_scope}." if rate is not None else "rate unavailable with zero views.")
        statistics["engagement"].append({"metric": name, "label": label, "count": count, "per_1000": rate,
                                         "historical_quantiles": engagement_reference.get(name, {}),
                                         "reference_posts": (group or age_reference).get("rows"), "reference_scope": reference_scope})
        if len(report["metrics"]) < 4:
            report["metrics"].append({"label": f"{label} / 1,000 views", "value": f"{rate:.1f}" if rate is not None else "—", "meaning": meaning, "tone": tone})
        if tone == "positive":
            report["strengths"].append(f"{label} per view are above the middle of the historical response reference.")
        elif tone == "attention":
            weak_metrics.append(name)

    actions = {
        "shares": ("Test a more shareable takeaway", "Shares per view are below the reference middle; this does not explain why.", "Try a useful tip, relatable moment or clear takeaway a viewer could send to someone."),
        "saves": ("Test a reason to return", "Saves per view are below the reference middle; this does not establish a content problem.", "Try a concise checklist, recipe, example or steps worth revisiting, if it fits this video."),
        "comments": ("Test a specific question", "Comments per view are below the reference middle; counts do not reveal sentiment.", "Ask one relevant question that viewers can answer from their own experience."),
        "likes": ("Test a clearer payoff", "Likes per view are below the reference middle; the cause is unknown.", "Make the promised result clear and check that the video delivers it before the ending."),
    }
    for name in weak_metrics[:2]:
        title, why, action = actions[name]
        report["priorities"].append(_action(title, why, action, facts[name]))
    if snapshot.views < 100:
        report["priorities"].insert(0, _action("Wait for a steadier sample", "A small number of viewers makes response rates unstable.", "Record another snapshot later before drawing conclusions. Avoid changing several things from this result alone.", facts["views"], "limited"))
    if not available:
        report["priorities"].append(_action("Add viewer response", "Views alone show reach, not whether people valued the video.", "Add shares, saves and comments from TikTok Studio; do not replace unavailable counts with zero.", "Engagement counts were not supplied.", "limited"))
    if not report["priorities"]:
        report["priorities"].append(_action("Build on this result with one test", "A single snapshot cannot identify which creative choice worked.", report["next_test"]["change"] + ". Keep the topic and format similar so you can compare.", facts.get(available[0], facts["views"]) if available else facts["views"]))
    elif len(report["priorities"]) < 3 and goal == "reach" and "retention" not in facts:
        report["priorities"].append(_action("Check where viewers leave", "Views and reactions cannot measure how long people watched.", "Open TikTok Studio and inspect the retention curve before choosing an opening or pacing edit.", "Watch time and retention are not in this dataset.", "limited"))
    report["priorities"] = report["priorities"][:3]
    report["strengths"] = report["strengths"][:2]
    report["headline"] = "Build on the viewer response" if report["strengths"] else "Choose one viewer-response experiment"
    if comparison:
        facts["reach_benchmark"] = "This post " + ("meets" if comparison["age_adjusted_viral"] else "does not meet") + " the frozen top-view benchmark for its age band. This is not a judgment of creative quality."
    return _finish(report, facts, goal, audience, commerce, commerce_snapshot, snapshot.views, market)


def draft_analytics(media, publication, prediction, bundle):
    metadata = bundle.metadata
    quantiles = metadata.get("validation_probability_quantiles", {})
    probability = prediction["historical_probability"]
    signal = "Limited evidence"
    if quantiles and metadata.get("selected_model") != "prevalence":
        signal = "Stronger historical signal" if probability >= quantiles["p75"] else "Lower historical signal" if probability < quantiles["p25"] else "Typical historical signal"
    signal_meaning = "Caption and post details only; creative quality still needs review."
    duration = f"{media['duration']:g} seconds"
    facts = {
        "scope": DRAFT_CAUTION,
        "model_signal": f"{signal}. {signal_meaning} This is an association, not the reason for a prediction.",
        "duration": f"Measured video length: {duration}.",
        "audio": "An audio track is present; audibility is unknown." if media["has_audio"] else "No audio track is present.",
        "framing": f"Measured framing: {media['orientation']}.",
        "caption": f"The supplied caption has {len(publication.caption)} characters.",
        "video_content": "The uploaded video is available for direct, timestamped creative observations. Sampled frames/audio may miss details.",
    }
    stats = prediction.get("statistics", {})
    if stats.get("training_baseline") is not None:
        facts["model_statistics"] = (f"Historical reach score: {probability:.1%}. "
                                     f"Training base rate: {stats['training_baseline']:.1%}. This compares historical metadata.")
    report = {
        "mode": "draft", "headline": "Plan one improvement before posting",
        "summary": f"{signal}. The useful next step is to check the opening, clarity and payoff against your goal.",
        "metrics": [
            {"label": "Historical signal", "value": signal, "meaning": signal_meaning, "tone": "neutral"},
            {"label": "Video length", "value": duration, "meaning": "Keep each section only if it helps deliver the payoff.", "tone": "neutral"},
        ],
        "strengths": [], "priorities": [], "next_test": _experiment(publication.goal),
        "caution": DRAFT_CAUTION, "source": "analytics",
    }
    if "target" in prediction:
        report["statistics"] = {"historical_score": probability, "score_scope": prediction["target"],
                                **{key: stats[key] for key in ("training_baseline", "holdout_score_group", "evaluation_scope") if key in stats}}
    if not publication.caption.strip():
        report["priorities"].append(_action("Write a clear post caption", "No caption was supplied for this draft.", "State who the video helps and the useful result. Match the wording to what the video actually delivers.", facts["caption"], "observed"))
    if not media["has_audio"]:
        report["priorities"].append(_action("Check the silent viewing experience", "The file has no audio track; that can be intentional.", "Preview it without explanation. Make sure on-screen text and visuals carry the key point, or add narration if needed.", facts["audio"], "observed"))
    if media["orientation"] != "portrait":
        report["priorities"].append(_action("Preview the mobile framing", "The clip is not portrait, so screen use deserves a quick check.", "Preview it on a phone and check subject visibility and readable text before choosing whether to reframe.", facts["framing"], "observed"))
    if len(report["priorities"]) < 2:
        report["priorities"].append(_action("Check the opening promise", "Local measurements cannot tell whether the first moment gives viewers a reason to stay.", "Preview the opening and identify the promised benefit. Use the optional video review for scene-specific edits.", "No creative observation was made by the metadata model.", "limited"))
    report["priorities"] = report["priorities"][:3]
    return _finish(report, facts, publication.goal, publication.audience, publication.commerce, market=publication.market)


def attach_interpretation(report, review, analytics):
    """AI can explain facts; it cannot replace computed metrics or scope limits."""
    report = {**report, "ai_status": review.get("status", "not_requested")}
    if "trend_context" in analytics:
        report["trend_context"] = analytics["trend_context"]
    coaching = review.get("coaching")
    if review.get("status") == "complete" and isinstance(coaching, dict):
        for name in ("headline", "summary", "strengths", "priorities", "next_test", "caption_idea", "opening_idea", "creative_plan"):
            if name in coaching:
                report[name] = coaching[name]
        if report.get("commerce_decision"):
            # Provider prose cannot replace the server-selected measurement or decision.
            report["next_test"] = {**report["next_test"], "watch": report["commerce_decision"]["primary_metric"]}
        report["source"] = "gemini"
    return report
