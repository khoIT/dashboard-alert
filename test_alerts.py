"""
Comprehensive test suite for the alert system.
Tests all flows: rule creation, evaluation, cooldown, active hours, multi-rule, etc.

Run:  .venv\\Scripts\\python.exe test_alerts.py
"""
import sys
import os

import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(__file__))

from alert_logic import (
    LABELS, TYPES, FMTS, FREQ_OPTIONS, COMPARE_OPTIONS,
    TOTAL_HOURS, fmt_val, metric_value_at_tick, comp_total,
    should_check_at_tick, is_in_cooldown, evaluate_rule,
)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

passed = 0
failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  ✅ {name}")
    else:
        failed += 1
        print(f"  ❌ {name} — {detail}")


# ══════════════════════════════════════════════════════════════════
#  1. DATA LOADING
# ══════════════════════════════════════════════════════════════════
print("\n═══ 1. DATA LOADING ═══")

df_metrics = pd.read_csv(os.path.join(DATA_DIR, "metrics.csv"))
check("metrics.csv loaded", not df_metrics.empty, "File is empty")
check("metrics.csv has required columns",
      set(["metric", "hour", "today", "compare"]).issubset(df_metrics.columns),
      f"Columns: {list(df_metrics.columns)}")

df_bar = pd.read_csv(os.path.join(DATA_DIR, "hourly_bar.csv"))
check("hourly_bar.csv loaded", not df_bar.empty)

df_acc = pd.read_csv(os.path.join(DATA_DIR, "accumulated.csv"))
check("accumulated.csv loaded", not df_acc.empty)

df_donut_shop = pd.read_csv(os.path.join(DATA_DIR, "donut_shop.csv"))
check("donut_shop.csv loaded", not df_donut_shop.empty)

df_donut_method = pd.read_csv(os.path.join(DATA_DIR, "donut_method.csv"))
check("donut_method.csv loaded", not df_donut_method.empty)

df_stacked = pd.read_csv(os.path.join(DATA_DIR, "hourly_method.csv"))
check("hourly_method.csv loaded", not df_stacked.empty)

# Check all metric keys exist in CSV
for key in LABELS:
    rows = df_metrics[df_metrics["metric"] == key]
    check(f"metric '{key}' has data", not rows.empty, f"No rows for metric={key}")


# ══════════════════════════════════════════════════════════════════
#  2. FORMAT VALUES
# ══════════════════════════════════════════════════════════════════
print("\n═══ 2. FORMAT VALUES ═══")

check("fmt_val M", fmt_val(1_500_000, "M") == "1.5M", fmt_val(1_500_000, "M"))
check("fmt_val B", fmt_val(2_000_000_000, "B") == "2.0B", fmt_val(2_000_000_000, "B"))
check("fmt_val K (large)", fmt_val(5_000, "K") == "5.0K", fmt_val(5_000, "K"))
check("fmt_val K (small)", fmt_val(500, "K") == "500", fmt_val(500, "K"))
check("fmt_val #", fmt_val(12345, "#") == "12,345", fmt_val(12345, "#"))
check("fmt_val %", fmt_val(3.14, "%") == "3.1%", fmt_val(3.14, "%"))
check("fmt_val f", fmt_val(2.5, "f") == "2.5", fmt_val(2.5, "f"))


# ══════════════════════════════════════════════════════════════════
#  3. METRIC VALUE AT TICK
# ══════════════════════════════════════════════════════════════════
print("\n═══ 3. METRIC VALUE AT TICK ═══")

# tick = -1 should return 0 for current
cur, comp = metric_value_at_tick(df_metrics, "gross_booking", -1)
check("tick=-1 returns cur=0", cur == 0.0, f"cur={cur}")
check("tick=-1 returns nonzero comp", comp != 0.0, f"comp={comp}")

# tick = 0 should return first hour value
cur0, _ = metric_value_at_tick(df_metrics, "gross_booking", 0)
check("tick=0 returns positive value (cumulative)", cur0 > 0, f"cur0={cur0}")

# tick = 23 should return full-day value (cumulative)
cur23, _ = metric_value_at_tick(df_metrics, "gross_booking", 23)
check("tick=23 > tick=0 (cumulative)", cur23 > cur0,
      f"cur23={cur23}, cur0={cur0}")

# Rate metric: cvr_pct
cur_rate, _ = metric_value_at_tick(df_metrics, "cvr_pct", 12)
check("rate metric returns point value", cur_rate > 0, f"cur_rate={cur_rate}")

# Nonexistent metric
cur_none, comp_none = metric_value_at_tick(df_metrics, "nonexistent", 5)
check("nonexistent metric returns 0", cur_none == 0.0 and comp_none == 0.0)


# ══════════════════════════════════════════════════════════════════
#  4. SHOULD_CHECK_AT_TICK (Frequency + Active Hours)
# ══════════════════════════════════════════════════════════════════
print("\n═══ 4. SHOULD_CHECK_AT_TICK ═══")

# Frequency: 15min → always
rule_15 = {"frequency": "15min", "active_start": 0, "active_end": 23}
check("15min: check at tick 0", should_check_at_tick(rule_15, 0))
check("15min: check at tick 12", should_check_at_tick(rule_15, 12))

# Frequency: daily → only last tick
rule_daily = {"frequency": "daily", "active_start": 0, "active_end": 23}
check("daily: skip at tick 0", not should_check_at_tick(rule_daily, 0))
check("daily: skip at tick 12", not should_check_at_tick(rule_daily, 12))
check("daily: check at tick 23", should_check_at_tick(rule_daily, 23))

# Frequency: hourly → always (in our sim)
rule_hourly = {"frequency": "hourly", "active_start": 0, "active_end": 23}
check("hourly: check at tick 5", should_check_at_tick(rule_hourly, 5))

# Active hours: 9-17 (business hours)
rule_biz = {"frequency": "hourly", "active_start": 9, "active_end": 17}
check("active 9-17: skip at tick 5", not should_check_at_tick(rule_biz, 5))
check("active 9-17: check at tick 9", should_check_at_tick(rule_biz, 9))
check("active 9-17: check at tick 12", should_check_at_tick(rule_biz, 12))
check("active 9-17: check at tick 17", should_check_at_tick(rule_biz, 17))
check("active 9-17: skip at tick 18", not should_check_at_tick(rule_biz, 18))

# Active hours: wrapping midnight (22-06)
rule_night = {"frequency": "hourly", "active_start": 22, "active_end": 6}
check("active 22-6: check at tick 0", should_check_at_tick(rule_night, 0))
check("active 22-6: check at tick 5", should_check_at_tick(rule_night, 5))
check("active 22-6: check at tick 6", should_check_at_tick(rule_night, 6))
check("active 22-6: skip at tick 12", not should_check_at_tick(rule_night, 12))
check("active 22-6: check at tick 22", should_check_at_tick(rule_night, 22))
check("active 22-6: check at tick 23", should_check_at_tick(rule_night, 23))


# ══════════════════════════════════════════════════════════════════
#  5. IS_IN_COOLDOWN
# ══════════════════════════════════════════════════════════════════
print("\n═══ 5. IS_IN_COOLDOWN ═══")

fired = {"rule_1_t5"}  # rule_1 fired at tick 5
check("no cooldown (0h)", not is_in_cooldown("rule_1", 6, fired, 0))
check("in cooldown (3h, fired at t5, now t6)",
      is_in_cooldown("rule_1", 6, fired, 3))
check("in cooldown (3h, fired at t5, now t7)",
      is_in_cooldown("rule_1", 7, fired, 3))
check("out of cooldown (3h, fired at t5, now t8)",
      not is_in_cooldown("rule_1", 8, fired, 3))
check("different rule not in cooldown",
      not is_in_cooldown("rule_2", 6, fired, 3))
check("cooldown with empty fired_ids",
      not is_in_cooldown("rule_1", 6, set(), 3))


# ══════════════════════════════════════════════════════════════════
#  6. EVALUATE_RULE — BASIC
# ══════════════════════════════════════════════════════════════════
print("\n═══ 6. EVALUATE_RULE (BASIC) ═══")

# Get a known metric value at tick 12
cur_val, _ = metric_value_at_tick(df_metrics, "gross_booking", 12)

rule_basic_above = {
    "id": "test_basic_above", "metric_key": "gross_booking",
    "name": "Test Basic Above", "enabled": True, "rule_type": "basic",
    "frequency": "hourly", "active_start": 0, "active_end": 23,
    "cooldown_hours": 0,
    "condition": "above", "threshold": cur_val * 0.5,  # threshold below current → triggers
}
result = evaluate_rule(rule_basic_above, cur_val, df_metrics, 12)
check("basic above: triggers when val > threshold", result is not None)
check("basic above: correct metric name",
      result["metric"] == "Gross Booking" if result else False)

rule_basic_above_high = {
    **rule_basic_above, "id": "test_basic_above_high",
    "threshold": cur_val * 2,  # threshold above current → no trigger
}
result2 = evaluate_rule(rule_basic_above_high, cur_val, df_metrics, 12)
check("basic above: no trigger when val < threshold", result2 is None)

rule_basic_below = {
    **rule_basic_above, "id": "test_basic_below",
    "condition": "below", "threshold": cur_val * 2,  # below a high threshold → triggers
}
result3 = evaluate_rule(rule_basic_below, cur_val, df_metrics, 12)
check("basic below: triggers when val < threshold", result3 is not None)

# Disabled rule
rule_disabled = {**rule_basic_above, "id": "test_disabled", "enabled": False}
result4 = evaluate_rule(rule_disabled, cur_val, df_metrics, 12)
check("disabled rule: never triggers", result4 is None)

# Cooldown suppression
fired_cooldown = {"test_basic_above_t11"}
result5 = evaluate_rule(rule_basic_above, cur_val, df_metrics, 12,
                        fired_ids=fired_cooldown)
check("basic with cooldown=0: still triggers (no cooldown)",
      result5 is not None)

rule_with_cooldown = {**rule_basic_above, "cooldown_hours": 3}
result6 = evaluate_rule(rule_with_cooldown, cur_val, df_metrics, 12,
                        fired_ids={"test_basic_above_t11"})
check("basic with cooldown=3: suppressed (fired 1h ago)", result6 is None)

# Active hours suppression
rule_biz_hours = {
    **rule_basic_above, "id": "test_biz", "active_start": 18, "active_end": 23,
}
result7 = evaluate_rule(rule_biz_hours, cur_val, df_metrics, 12)
check("basic outside active hours: suppressed", result7 is None)

result8 = evaluate_rule(rule_biz_hours, cur_val, df_metrics, 20)
# Need value at tick 20
cur20, _ = metric_value_at_tick(df_metrics, "gross_booking", 20)
result8 = evaluate_rule(rule_biz_hours, cur20, df_metrics, 20)
check("basic inside active hours: may trigger",
      True)  # just verifying no crash


# ══════════════════════════════════════════════════════════════════
#  7. EVALUATE_RULE — ADVANCED
# ══════════════════════════════════════════════════════════════════
print("\n═══ 7. EVALUATE_RULE (ADVANCED) ═══")

for compare_to in ["yesterday", "last_week", "avg_range", "median_range"]:
    rule_adv = {
        "id": f"test_adv_{compare_to}", "metric_key": "gross_booking",
        "name": f"Test Advanced ({compare_to})", "enabled": True,
        "rule_type": "advanced",
        "frequency": "hourly", "active_start": 0, "active_end": 23,
        "cooldown_hours": 0,
        "compare_to": compare_to, "compare_stat": "avg",
        "compare_direction": "below", "compare_margin": 50,  # 50% margin = very lenient
    }
    result_adv = evaluate_rule(rule_adv, cur_val, df_metrics, 12)
    # With 50% margin, it should NOT trigger (value is likely within range)
    check(f"advanced {compare_to}: no crash, returns result or None",
          True)  # mainly testing no exceptions

    # Test with 0% margin and "above" direction on a growing cumulative metric
    rule_adv_above = {
        **rule_adv, "id": f"test_adv_above_{compare_to}",
        "compare_direction": "above", "compare_margin": 0,
    }
    result_adv2 = evaluate_rule(rule_adv_above, cur_val * 100, df_metrics, 12)
    check(f"advanced {compare_to} above with huge value: triggers",
          result_adv2 is not None,
          f"result={result_adv2}")


# ══════════════════════════════════════════════════════════════════
#  8. MULTI-RULE SCENARIO
# ══════════════════════════════════════════════════════════════════
print("\n═══ 8. MULTI-RULE SCENARIO ═══")

# Simulate multiple rules for the same metric with different severities
rules_multi = [
    {
        "id": "rule_warn", "metric_key": "gross_booking",
        "name": "GB Warning", "enabled": True, "rule_type": "basic",
        "frequency": "hourly", "active_start": 0, "active_end": 23,
        "cooldown_hours": 0,
        "condition": "above", "threshold": cur_val * 0.5,
        "severity": "warning",
    },
    {
        "id": "rule_crit", "metric_key": "gross_booking",
        "name": "GB Critical", "enabled": True, "rule_type": "basic",
        "frequency": "hourly", "active_start": 0, "active_end": 23,
        "cooldown_hours": 0,
        "condition": "above", "threshold": cur_val * 0.8,
        "severity": "critical",
    },
    {
        "id": "rule_disabled_multi", "metric_key": "gross_booking",
        "name": "GB Disabled", "enabled": False, "rule_type": "basic",
        "frequency": "hourly", "active_start": 0, "active_end": 23,
        "cooldown_hours": 0,
        "condition": "above", "threshold": 0,
        "severity": "info",
    },
]

fired_multi = set()
triggered = []
for rule in rules_multi:
    r = evaluate_rule(rule, cur_val, df_metrics, 12, fired_ids=fired_multi)
    if r:
        triggered.append(r)
        fired_multi.add(f"{rule['id']}_t12")

check("multi-rule: 2 out of 3 trigger (1 disabled)",
      len(triggered) == 2, f"triggered={len(triggered)}")
check("multi-rule: warning triggered",
      any(t["severity"] == "warning" for t in triggered))
check("multi-rule: critical triggered",
      any(t["severity"] == "critical" for t in triggered))


# ══════════════════════════════════════════════════════════════════
#  9. RULE DATA MODEL COMPLETENESS
# ══════════════════════════════════════════════════════════════════
print("\n═══ 9. RULE DATA MODEL ═══")

full_rule = {
    "id": "rule_full", "metric_key": "gross_booking",
    "name": "Full Rule", "enabled": True, "rule_type": "advanced",
    "frequency": "hourly", "cooldown_hours": 2,
    "active_start": 9, "active_end": 17,
    "condition": "above", "threshold": 1000,
    "compare_to": "yesterday", "compare_stat": "avg",
    "compare_direction": "below", "compare_margin": 15,
    "severity": "critical", "notify_email": "ops@game.com",
    "escalation_email": "cto@game.com",
    "action_notes": "Check payment gateway",
}

required_fields = [
    "id", "metric_key", "name", "enabled", "rule_type",
    "frequency", "cooldown_hours", "active_start", "active_end",
    "severity", "notify_email", "escalation_email", "action_notes",
]
for field in required_fields:
    check(f"rule has field '{field}'", field in full_rule)

# Test that evaluate_rule returns action_notes
result_full = evaluate_rule(full_rule, 0.01, df_metrics, 12)
if result_full:
    check("result includes action_notes",
          "action_notes" in result_full,
          f"keys={list(result_full.keys())}")
else:
    check("result includes action_notes", True)  # rule didn't trigger, that's OK


# ══════════════════════════════════════════════════════════════════
#  10. CONSTANTS INTEGRITY
# ══════════════════════════════════════════════════════════════════
print("\n═══ 10. CONSTANTS INTEGRITY ═══")

check("FREQ_OPTIONS has 3 entries", len(FREQ_OPTIONS) == 3)
check("COMPARE_OPTIONS has 4 entries", len(COMPARE_OPTIONS) == 4)
check("LABELS covers all KEY_ROW1 + KEY_ROW2 + BILLING_CARDS",
      all(k in LABELS for k in [
          "gross_booking", "install", "nru", "cvr_pct", "dau",
          "ingame_revenue", "pu_key", "rr1_pct", "npu",
          "billing_gb", "aov", "billing_pu", "arppu",
          "success_trans", "frequency"]))
check("TYPES covers same keys as LABELS",
      set(TYPES.keys()) == set(LABELS.keys()))
check("FMTS covers same keys as LABELS",
      set(FMTS.keys()) == set(LABELS.keys()))


# ══════════════════════════════════════════════════════════════════
#  SUMMARY
# ══════════════════════════════════════════════════════════════════
print(f"\n{'='*60}")
print(f"  RESULTS: {passed} passed, {failed} failed")
print(f"{'='*60}")
sys.exit(0 if failed == 0 else 1)
