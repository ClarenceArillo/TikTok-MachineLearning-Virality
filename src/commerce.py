"""Commerce decisions from supplied data, with explicit denominators and uncertainty."""
import math

from src.schemas import CommerceContext
from src.strategies import strategy_pack, sources_for

GOAL_LABELS = {"product_promotion": "Product interest", "affiliate": "Affiliate earnings", "seller": "Shop orders"}


def _rate(numerator, denominator):
    return numerator / denominator if numerator is not None and denominator is not None and denominator > 0 else None


def _wilson(successes, trials):
    """Descriptive interval only when counts can represent Bernoulli trials."""
    if successes is None or trials is None or trials <= 0 or successes > trials:
        return None
    p, z = successes / trials, 1.96
    divisor = 1 + z*z/trials
    centre = (p + z*z/(2*trials)) / divisor
    spread = z*math.sqrt(p*(1-p)/trials + z*z/(4*trials*trials)) / divisor
    return [max(0, centre-spread), min(1, centre+spread)]


def commerce_report(mode, goal, audience="", context=None, snapshot=None, views=None):
    context = context or CommerceContext()
    pack = strategy_pack(goal, context.market)
    facts = {
        "commerce_scope": "No commerce prediction model is trained. Supplied counts are descriptive and unverified. Views do not measure sales or profit.",
        "commerce_goal": f"Selected outcome: {GOAL_LABELS[goal]}. Target market: {context.market}. Requested advice language: {context.language}.",
    }
    metrics, actions, uncertainties = [], [], []

    def action(title, why, change, fact_ids, rule_ids, confidence="suggested"):
        actions.append({"title": title, "why": why, "action": change,
                        "evidence": " ".join(facts[key] for key in fact_ids), "evidence_ids": fact_ids,
                        "strategy_ids": rule_ids, "sources": sources_for(pack, rule_ids), "confidence": confidence})

    product = context.product_name.strip()
    # User-entered product claims remain briefing, never verified facts.
    if not product or not context.benefit.strip():
        action("Define the product and its useful result", "Specific advice needs a product and a benefit you can substantiate.",
               "Add the product name and one supported benefit. Include the main buyer question so the review can choose a relevant proof segment.",
               ["commerce_goal"], ["demonstrate_value", "buyer_objection"], "limited")
    primary_metric = "Product clicks / product impressions"
    change = "Test one opening that demonstrates the product's supported benefit; keep the offer and CTA unchanged."
    focus = "Make the product's value easy to verify"
    reason = "A draft has no measured shopping response. Choose a product-specific demonstration to test."
    if mode == "draft":
        specific_change = (f"Show {product} in use. Demonstrate the briefed benefit: {context.benefit}. Verify the claim before publishing."
                           if product and context.benefit.strip() else change)
        if context.buyer_objection.strip():
            specific_change += f" Address the supplied buyer question: {context.buyer_objection}."
        action("Plan a proof-led opening", reason, specific_change, ["commerce_scope"], ["demonstrate_value", "buyer_objection"])
        destination = {"product_anchor": "the product link attached to this post", "shop": "your shop", "website": "your website", "profile": "your profile"}[context.destination]
        action("Use one shopping next step", "A clear destination makes the product-interest test measurable.",
               f"Close with one specific invitation to visit {destination}. Match that promise to the actual listing.",
               ["commerce_goal"], ["one_cta"])
    else:
        values = snapshot.model_dump() if snapshot else {}
        for key in ("product_impressions", "product_clicks", "orders", "gross_revenue", "commission_earned", "ad_spend"):
            if values.get(key) is not None:
                facts[key] = f"User-supplied {key.replace('_', ' ')}: {values[key]:,}."
        currency = values.get("currency", "PHP")
        attribution = values.get("attribution", "unknown")
        window = values.get("reporting_window", "")
        facts["commerce_attribution"] = f"Attribution: {attribution}. Reporting window: {window or 'not supplied'}. Currency: {currency}. All counts must refer to the same post/product/window."
        impressions, clicks, orders = [values.get(key) for key in ("product_impressions", "product_clicks", "orders")]
        ctr, cvr = _rate(clicks, impressions), _rate(orders, clicks)
        for label, value, numerator, denominator, key in [
            ("Product click rate", ctr, clicks, impressions, "product_ctr"),
            ("Orders / product clicks", cvr, orders, clicks, "click_to_order"),
        ]:
            if value is not None:
                interval = _wilson(numerator, denominator)
                # Repeated clicks and multi-item orders need not be Bernoulli outcomes.
                meaning = f"{numerator:,} / {denominator:,}. Descriptive ratio; not a benchmark."
                if interval:
                    meaning += f" Approx. 95% range {interval[0]*100:.1f}–{interval[1]*100:.1f}% if independent, one-outcome-per-exposure trials."
                else:
                    meaning += " Event counts may repeat; no binomial interval applies."
                metrics.append({"label": label, "value": f"{value*100:.2f}%", "meaning": meaning, "tone": "neutral", "interval": interval})
                facts[key] = label + f": {value*100:.2f}%. " + meaning
        if orders is not None:
            metrics.append({"label": "Recorded orders", "value": f"{orders:,}", "meaning": "Attributed orders, not incremental sales or profit.", "tone": "neutral"})
        money_key = "commission_earned" if goal == "affiliate" else "gross_revenue"
        money = values.get(money_key)
        if money is not None:
            metrics.append({"label": "Recorded commission" if goal == "affiliate" else "Recorded GMV", "value": f"{currency} {money:,.2f}", "meaning": "Confirm refunds, fees and the attribution window before comparing.", "tone": "neutral"})
            if views and goal == "affiliate":
                facts["commission_per_1000"] = f"Recorded commission per 1,000 video views: {currency} {money/views*1000:.2f}. Not forecast earnings."
                metrics.insert(0, {"label": "Commission / 1,000 views", "value": f"{currency} {money/views*1000:.2f}", "meaning": "Actual supplied commission, normalized by recorded video views; not a forecast.", "tone": "neutral"})
        if values.get("ad_spend") and values.get("gross_revenue") is not None:
            facts["revenue_spend"] = f"Recorded GMV / spend: {values['gross_revenue']/values['ad_spend']:.2f}x. Attribution: {attribution}. This is not incremental ROAS or profit."
        if not window or attribution == "unknown":
            uncertainties.append("Reporting window or traffic attribution is unspecified; do not compare campaign efficiency yet.")
        if impressions is None or clicks is None:
            focus = "Measure product interest first"
            reason = "Views and reactions cannot reveal how often viewers opened the product."
            change = "Record product impressions and product clicks for this post in one reporting window."
            action("Add the missing shopping denominator", reason, change, ["commerce_scope"], ["one_cta", "attribution_first"], "limited")
        elif impressions == 0:
            focus = "Check that the shopping destination is visible"
            reason = "The supplied snapshot has zero product impressions; there is no click-rate denominator."
            change = "Verify the attached product and destination, then collect a later same-window snapshot."
            action(focus, reason, change, ["product_impressions"], ["one_cta"], "limited")
        elif clicks == 0:
            focus = "Test the step from product exposure to a click"
            reason = "Product impressions were recorded with zero clicks. The cause and comparison baseline are unknown."
            change = "Test only the product CTA wording; keep the product, offer and demonstration unchanged."
            action(focus, reason, change, ["product_ctr"], ["one_cta"])
        elif orders is None:
            focus = "Connect product interest to orders"
            reason = "Clicks are present, but attributed orders were not supplied. Conversion cannot be assessed."
            primary_metric = "Orders / product clicks"
            change = "Record orders for the same product, post and attribution window before choosing a conversion edit."
            action(focus, reason, change, ["product_clicks", "commerce_attribution"], ["attribution_first"], "limited")
        elif orders == 0:
            focus = "Investigate the step after the product click"
            reason = "The snapshot records clicks but zero attributed orders. It cannot identify the cause."
            primary_metric = "Orders / product clicks"
            change = "Check listing consistency, delivered price, stock and variants; test one verified buyer objection while keeping the offer unchanged."
            action(focus, reason, change, ["click_to_order"], ["listing_alignment", "buyer_objection"])
        else:
            focus = "Test efficiency against your own comparable posts"
            reason = "Orders are recorded, but no matched baseline establishes whether this result is strong."
            primary_metric = "Recorded commission per 1,000 views" if goal == "affiliate" else "Orders / product clicks"
            change = "Test one proof segment against your own similar-product post; hold price, audience and traffic source steady."
            action(focus, reason, change, ["click_to_order", "commerce_attribution"], ["one_variable", "attribution_first"])
        if money_key not in facts and goal in {"affiliate", "seller"}:
            action("Record the outcome that pays you", "Orders and reach alone cannot establish earnings or profit.",
                   "Add actual commission after adjustments." if goal == "affiliate" else "Record GMV, costs, fees, shipping and refunds before drawing a profit conclusion.",
                   ["commerce_scope"], ["attribution_first"], "limited")
        uncertainties.append("No matched Philippines/category commerce benchmark is available. These rates are not rated good or bad.")
    if goal == "affiliate" and mode == "draft":
        primary_metric = "Recorded commission per 1,000 views, with product click rate as a diagnostic"
    elif goal == "seller" and mode == "draft":
        primary_metric = "Orders / product clicks, then contribution after costs"
    next_test = {"change": change, "watch": primary_metric,
                 "success_signal": "Compare with your own similar-product posts at the same age, attribution window and traffic mix. Repeat before treating a difference as a pattern."}
    plan = {"focus": focus, "reason": reason, "unknowns": uncertainties,
            "goal_label": GOAL_LABELS[goal], "market": context.market, "primary_metric": primary_metric,
            "measurement_notes": [facts[key] for key in ("commerce_attribution", "revenue_spend", "commission_per_1000") if key in facts]}
    report = {"headline": focus, "summary": reason, "metrics": metrics, "strengths": [], "priorities": actions[:3],
              "next_test": next_test, "commerce_decision": plan, "strategy_basis": pack,
              "caution": facts["commerce_scope"]}
    return report, facts, pack
