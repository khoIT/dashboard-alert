"""
Pure business logic for alert evaluation — no Streamlit dependency.
Imported by both app.py (runtime) and test_alerts.py (testing).
"""
import numpy as np

TOTAL_HOURS = 24
TICK_INTERVAL = 2.5

# ── Metric display config ────────────────────────────────────────
LABELS = {
    "gross_booking":"Gross Booking","install":"Install","nru":"NRU",
    "cvr_pct":"CVR%","dau":"DAU","ingame_revenue":"Ingame Revenue",
    "pu_key":"PU","rr1_pct":"RR1%","npu":"NPU",
    "billing_gb":"Gross Booking","aov":"AOV","billing_pu":"PU",
    "arppu":"ARPPU","success_trans":"Success Trans","frequency":"Frequency",
}
TYPES = {
    "gross_booking":"cum","install":"cum","nru":"cum","cvr_pct":"rate",
    "dau":"rate","ingame_revenue":"cum","pu_key":"cum","rr1_pct":"rate",
    "npu":"cum","billing_gb":"cum","aov":"rate","billing_pu":"cum",
    "arppu":"rate","success_trans":"cum","frequency":"rate",
}
FMTS = {
    "gross_booking":"M","install":"M","nru":"K","cvr_pct":"%","dau":"K",
    "ingame_revenue":"M","pu_key":"K","rr1_pct":"%","npu":"K",
    "billing_gb":"B","aov":"K","billing_pu":"#","arppu":"K",
    "success_trans":"#","frequency":"f",
}
KEY_ROW1 = ["gross_booking","install","nru","cvr_pct","dau"]
KEY_ROW2 = ["ingame_revenue","pu_key","rr1_pct","npu"]
BILLING_CARDS = ["billing_gb","aov","billing_pu","arppu","success_trans","frequency"]

FREQ_OPTIONS = {"15min": "Every 15 minutes", "hourly": "Every hour", "daily": "Daily"}
COMPARE_OPTIONS = {
    "yesterday": "Yesterday (same hour)",
    "last_week": "Same day last week",
    "avg_range": "Average over date range",
    "median_range": "Median over date range",
}


def fmt_val(v, f):
    if f == "M":
        return f"{v/1e6:.1f}M"
    if f == "B":
        return f"{v/1e9:.1f}B"
    if f == "K":
        return f"{v/1e3:.1f}K" if abs(v) >= 1000 else f"{v:,.0f}"
    if f == "#":
        return f"{v:,.0f}"
    if f == "%":
        return f"{v:.1f}%"
    if f == "f":
        return f"{v:.1f}"
    return str(v)


def comp_total(rows, mtype):
    if mtype == "cum":
        return rows["compare"].sum()
    else:
        return rows["compare"].mean()


def metric_value_at_tick(df_metrics, key, tick):
    """Get the current display value for a metric at the given tick."""
    rows = df_metrics[df_metrics["metric"] == key]
    if rows.empty:
        return 0.0, 0.0
    mtype = TYPES[key]
    if tick < 0:
        return 0.0, comp_total(rows, mtype)
    idx = min(tick, TOTAL_HOURS - 1)
    if mtype == "cum":
        cur = rows[rows["hour"] <= idx]["today"].sum()
    else:
        cur = float(rows[rows["hour"] == idx]["today"].iloc[0])
    comp = comp_total(rows, mtype)
    return float(cur), float(comp)


# ── Alert evaluation ─────────────────────────────────────────────
def should_check_at_tick(rule, tick):
    """Return True if this rule should be evaluated at the given tick."""
    a_start = rule.get("active_start", 0)
    a_end = rule.get("active_end", 23)
    if a_start <= a_end:
        if not (a_start <= tick <= a_end):
            return False
    else:  # wraps midnight, e.g. 22-06
        if a_end < tick < a_start:
            return False

    freq = rule.get("frequency", "hourly")
    if freq == "15min":
        return True
    elif freq == "daily":
        return tick == TOTAL_HOURS - 1
    else:  # hourly
        return True


def is_in_cooldown(rule_id, tick, fired_ids, cooldown_hours):
    """Check if rule fired recently within cooldown window."""
    if cooldown_hours <= 0:
        return False
    for past_tick in range(max(0, tick - cooldown_hours + 1), tick):
        if f"{rule_id}_t{past_tick}" in fired_ids:
            return True
    return False


def evaluate_rule(rule, cur_val, df_metrics, tick, fired_ids=None):
    if not rule.get("enabled"):
        return None
    if not should_check_at_tick(rule, tick):
        return None
    if fired_ids and is_in_cooldown(
            rule["id"], tick, fired_ids, rule.get("cooldown_hours", 0)):
        return None

    key = rule["metric_key"]
    if rule["rule_type"] == "basic":
        cond, thr = rule["condition"], rule["threshold"]
        triggered = (cond == "above" and cur_val > thr) or \
                    (cond == "below" and cur_val < thr)
        if not triggered:
            return None
        cond_desc = f"{cond} {fmt_val(thr, FMTS[key])}"
    elif rule["rule_type"] == "advanced":
        rows = df_metrics[df_metrics["metric"] == key]
        mtype = TYPES[key]
        compare_to = rule.get("compare_to", "yesterday")
        idx = max(0, min(tick, TOTAL_HOURS - 1))

        if compare_to == "yesterday":
            if mtype == "cum":
                ref = rows[rows["hour"] <= idx]["compare"].sum()
            else:
                ref = float(rows[rows["hour"] == idx]["compare"].iloc[0])
        elif compare_to == "last_week":
            if mtype == "cum":
                ref = rows[rows["hour"] <= idx]["compare"].sum() * 0.95
            else:
                ref = float(rows[rows["hour"] == idx]["compare"].iloc[0]) * 0.95
        elif compare_to == "avg_range":
            ref = float(rows[rows["hour"] <= idx]["compare"].mean())
            if mtype == "cum":
                ref = rows[rows["hour"] <= idx]["compare"].sum()
        elif compare_to == "median_range":
            ref = float(rows[rows["hour"] <= idx]["compare"].median())
            if mtype == "cum":
                ref = float(np.median(rows[rows["hour"] <= idx]["compare"].values.cumsum()))
        else:
            ref = comp_total(rows, mtype)

        margin = rule.get("compare_margin", 0) / 100.0
        direction = rule.get("compare_direction", "below")
        triggered = (direction == "below" and cur_val < ref * (1 - margin)) or \
                    (direction == "above" and cur_val > ref * (1 + margin))
        if not triggered:
            return None
        compare_label = COMPARE_OPTIONS.get(compare_to, compare_to)
        cond_desc = f"{direction} {compare_label} by {rule.get('compare_margin',0)}%"
    else:
        return None

    freq_label = FREQ_OPTIONS.get(rule.get("frequency", "hourly"), "Hourly")
    return {
        "rule_id": rule["id"], "name": rule["name"],
        "metric": LABELS[key], "metric_key": key,
        "severity": rule.get("severity", "warning"),
        "current": cur_val, "current_fmt": fmt_val(cur_val, FMTS[key]),
        "condition_desc": cond_desc, "frequency": freq_label,
        "action_notes": rule.get("action_notes", ""),
        "time": f"2025-10-25 {tick:02d}:00",
    }
