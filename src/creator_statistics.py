"""Measured view growth and a transparent short-horizon scenario."""
from statistics import median, quantiles


def growth_statistics(latest, prior):
    if latest is None or not prior:
        return None
    points = sorted([*prior, latest], key=lambda snapshot: snapshot.age_days)
    first, last = points[0], points[-1]
    elapsed = last.age_days - first.age_days
    change = last.views - first.views
    intervals = [(right.age_days - left.age_days, right.views - left.views)
                 for left, right in zip(points, points[1:])]
    count_decreased = any(delta < 0 for _, delta in intervals)
    report = {
        "points": [{"age_days": point.age_days, "views": point.views} for point in points],
        "elapsed_days": elapsed, "view_change": change,
        "relative_change": change / first.views if first.views else None,
        "views_per_day": change / elapsed if elapsed >= 1 / 1440 else None,
        "count_decreased": count_decreased,
    }
    # A scenario uses at most five recent intervals of at least one hour each.
    recent = intervals[-5:]
    if count_decreased or len(recent) < 3 or any(days < 1 / 24 - 1e-10 for days, _ in recent):
        return report
    horizon = min(1, sum(days for days, _ in recent))
    rates = [delta / days for days, delta in recent]
    lower, _, upper = quantiles(rates, n=4, method="inclusive")
    report["projection"] = {
        "age_days": last.age_days + horizon, "horizon_hours": horizon * 24,
        "views": round(last.views + median(rates) * horizon),
        "lower_scenario": round(last.views + lower * horizon),
        "upper_scenario": round(last.views + upper * horizon),
        "intervals": len(rates), "method": "Recent median view rate and its observed middle 50% of interval rates",
    }
    return report
