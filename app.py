"""
Push Alerts Demo — Nexus Real-time Dashboard with alert configuration.
Run:  .venv\\Scripts\\streamlit.exe run app.py --server.port 8503
"""
import streamlit as st
import pandas as pd
import numpy as np
import time
import os
import smtplib
from collections import defaultdict
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import json
from streamlit_echarts import st_echarts
from charts import accumulated_line, hourly_bar_line, donut_shop, donut_payment, hourly_stacked_method
from alert_logic import (
    TOTAL_HOURS, TICK_INTERVAL, LABELS, TYPES, FMTS,
    KEY_ROW1, KEY_ROW2, BILLING_CARDS,
    FREQ_OPTIONS, COMPARE_OPTIONS,
    fmt_val, comp_total, metric_value_at_tick,
    should_check_at_tick, is_in_cooldown, evaluate_rule,
)

# ── Alert rules persistence ──────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
RULES_FILE = os.path.join(DATA_DIR, "alert_rules.json")

def load_rules():
    """Load alert rules from JSON file."""
    if os.path.exists(RULES_FILE):
        try:
            with open(RULES_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("rules", []), data.get("rule_counter", 0)
        except (json.JSONDecodeError, IOError):
            return [], 0
    return [], 0

def save_rules():
    """Persist current alert rules to JSON file."""
    data = {
        "rules": st.session_state.alert_rules,
        "rule_counter": st.session_state.get("rule_counter", 0),
    }
    try:
        with open(RULES_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except IOError:
        pass

# ── Load CSV data (cached) ───────────────────────────────────────

@st.cache_data
def load_metrics():
    return pd.read_csv(os.path.join(DATA_DIR, "metrics.csv"))

@st.cache_data
def load_hourly_bar():
    return pd.read_csv(os.path.join(DATA_DIR, "hourly_bar.csv"))

@st.cache_data
def load_accumulated():
    return pd.read_csv(os.path.join(DATA_DIR, "accumulated.csv"))

@st.cache_data
def load_donut_shop():
    return pd.read_csv(os.path.join(DATA_DIR, "donut_shop.csv"))

@st.cache_data
def load_donut_method():
    return pd.read_csv(os.path.join(DATA_DIR, "donut_method.csv"))

@st.cache_data
def load_hourly_method():
    return pd.read_csv(os.path.join(DATA_DIR, "hourly_method.csv"))


# ── Email sending ────────────────────────────────────────────────
def send_alert_email(smtp_cfg, alert_info, dashboard_url="http://localhost:8503"):
    recipient = alert_info.get("recipient", smtp_cfg.get("recipient", ""))
    if not smtp_cfg.get("sender") or not smtp_cfg.get("password") or not recipient:
        return False, "SMTP not configured"
    sev = alert_info["severity"].upper()
    colors = {"CRITICAL": "#EF4444", "WARNING": "#F59E0B", "INFO": "#3B82F6"}
    html = f"""<html><body style="font-family:Arial,sans-serif;color:#111827;">
    <div style="border-left:4px solid {colors.get(sev,'#999')};padding:12px;margin:8px 0;">
    <h2 style="color:{colors.get(sev,'#333')}">⚠️ [{sev}] {alert_info['name']}</h2>
    <p><b>Metric:</b> {alert_info['metric']}</p>
    <p><b>Current Value:</b> {alert_info['current_fmt']}</p>
    <p><b>Condition:</b> {alert_info.get('condition_desc','')}</p>
    <p><b>Time:</b> {alert_info['time']}</p>
    <hr><p><a href="{dashboard_url}" style="color:#3B82F6;font-weight:bold;">View Dashboard →</a></p>
    </div></body></html>"""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"[{sev}] Alert: {alert_info['name']} — {alert_info['metric']}"
    msg["From"] = smtp_cfg["sender"]
    msg["To"] = recipient
    msg.attach(MIMEText(html, "html"))
    try:
        with smtplib.SMTP(smtp_cfg.get("server", "smtp.gmail.com"),
                          smtp_cfg.get("port", 587)) as s:
            s.starttls()
            s.login(smtp_cfg["sender"], smtp_cfg["password"])
            s.sendmail(smtp_cfg["sender"], recipient, msg.as_string())
        return True, "Sent"
    except Exception as e:
        return False, str(e)


# ══════════════════════════════════════════════════════════════════
#  PAGE CONFIG
# ══════════════════════════════════════════════════════════════════
st.set_page_config(page_title="Nexus — Real-time Dashboard", page_icon="⬡",
                   layout="wide")

# ── CSS: Minimal overrides on top of Streamlit light theme ────
st.markdown("""<style>
/* Main app background */
.stApp, [data-testid="stAppViewContainer"],
[data-testid="stHeader"] {
    background-color: #e3e1e1 !important;
}

/* ── Sidebar: dark slate ── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1E293B 0%, #0F172A 100%) !important;
    border-right: 1px solid #334155 !important;
}
section[data-testid="stSidebar"] * {
    color: #F1F5F9 !important;
}
section[data-testid="stSidebar"] code {
    background-color: #334155 !important;
    color: #93C5FD !important;
    padding: 2px 6px !important;
    border-radius: 4px !important;
}
section[data-testid="stSidebar"] .stProgress p,
section[data-testid="stSidebar"] .stMarkdown p {
    color: #E2E8F0 !important;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] h4 {
    color: #FFFFFF !important;
    font-weight: 600 !important;
}
section[data-testid="stSidebar"] label {
    color: #CBD5E1 !important;
    font-weight: 500 !important;
}
section[data-testid="stSidebar"] input {
    background-color: #334155 !important;
    color: #F1F5F9 !important;
    border: 1px solid #475569 !important;
    border-radius: 6px !important;
}
section[data-testid="stSidebar"] button {
    background-color: #3B82F6 !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 6px !important;
    font-weight: 500 !important;
}
section[data-testid="stSidebar"] button:hover {
    background-color: #2563EB !important;
}
section[data-testid="stSidebar"] .stProgress > div > div {
    background-color: #3B82F6 !important;
}
section[data-testid="stSidebar"] hr {
    border-color: #334155 !important;
    opacity: 0.5 !important;
}

/* Hide default nav */
[data-testid="stSidebarNav"] { display: none; }

/* Main container width */
.main .block-container {
    max-width: 98% !important;
    padding: 0.4rem 1rem !important;
}

/* ── Metric cards ── */
.mc {
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    padding: 10px 14px;
    background: #FFFFFF;
    margin-bottom: 2px;
}
.mc.alert-on {
    border-left: 3px solid #F59E0B;
    border-color: #F59E0B;
}
.mc-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.82em;
    color: #6B7280;
}
.mc-val {
    font-size: 1.55em;
    font-weight: 700;
    color: #111827;
    margin: 2px 0;
}
.mc-val.orange { color: #F97316; }
.mc-up { font-size: 0.78em; color: #16A34A; }
.mc-dn { font-size: 0.78em; color: #EF4444; }

/* ── Chart cards ── */
.chart-card {
    border: 1px solid #E5E7EB;
    border-radius: 10px;
    padding: 14px 16px;
    background: #FFFFFF;
    margin-bottom: 8px;
}
.chart-title {
    font-size: 0.92em;
    font-weight: 600;
    color: #374151;
    margin-bottom: 6px;
}

/* ── Alert log (sidebar) ── */
.alog {
    padding: 6px 10px;
    border-left: 3px solid #F59E0B;
    margin: 4px 0;
    background: rgba(251, 191, 36, 0.15) !important;
    border-radius: 6px;
    font-size: 0.8em;
    color: #FCD34D !important;
    border: 1px solid rgba(251, 191, 36, 0.3) !important;
}
.alog.crit {
    border-left-color: #EF4444;
    background: rgba(239, 68, 68, 0.15) !important;
    color: #FCA5A5 !important;
    border: 1px solid rgba(239, 68, 68, 0.3) !important;
}

/* ── Header bar ── */
.hdr {
    background: linear-gradient(135deg, #1E293B, #1E40AF);
    color: #FFFFFF;
    padding: 10px 20px;
    border-radius: 8px;
    margin-bottom: 10px;
}
.hdr * { color: #FFFFFF !important; }
.hdr-inner {
    display: flex;
    justify-content: space-between;
    align-items: center;
}

/* ── Dialog: light clean style ── */
div[data-testid="stDialog"] > div {
    border-radius: 14px !important;
    box-shadow: 0 12px 40px rgba(15, 23, 42, 0.18) !important;
    border: 1px solid #E2E8F0 !important;
}
div[data-testid="stDialog"] h3 {
    font-weight: 700 !important;
    font-size: 1.3em !important;
    padding-bottom: 10px !important;
    border-bottom: 2px solid #3B82F6 !important;
    margin-bottom: 16px !important;
}
div[data-testid="stDialog"] label {
    font-weight: 600 !important;
    font-size: 0.85em !important;
    text-transform: uppercase !important;
    letter-spacing: 0.5px !important;
}

/* ── Global dropdown popover (renders outside dialog as portal) ── */
ul[role="listbox"],
div[role="listbox"] {
    background-color: #FFFFFF !important;
}
li[role="option"],
div[role="option"] {
    background-color: #FFFFFF !important;
    color: #0F172A !important;
}
li[role="option"]:hover,
div[role="option"]:hover,
li[role="option"][aria-selected="true"],
div[role="option"][aria-selected="true"] {
    background-color: #EFF6FF !important;
}
</style>""", unsafe_allow_html=True)

# ── Session state init ───────────────────────────────────────────
_saved_rules, _saved_counter = load_rules()
defaults = {
    "sim_tick": -1, "sim_running": False,
    "alert_rules": _saved_rules, "alert_log": [], "fired_ids": set(),
    "rule_counter": _saved_counter,
    "smtp": {"server": "smtp.gmail.com", "port": 587,
             "sender": "", "password": "", "recipient": ""},
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

# Load SMTP from Streamlit secrets if available (for deployment)
try:
    if "smtp" in st.secrets:
        st.session_state.smtp.update({
            "server": st.secrets.smtp.get("server", "smtp.gmail.com"),
            "port": st.secrets.smtp.get("port", 587),
            "sender": st.secrets.smtp.get("sender", ""),
            "password": st.secrets.smtp.get("password", ""),
            "recipient": st.secrets.smtp.get("recipient", ""),
        })
except Exception:
    pass  # No secrets file, use sidebar input instead

tick = st.session_state.sim_tick

# ── Load all data from CSV ───────────────────────────────────────
df_metrics     = load_metrics()
df_bar         = load_hourly_bar()
df_acc         = load_accumulated()
df_donut_shop  = load_donut_shop()
df_donut_method = load_donut_method()
df_stacked     = load_hourly_method()

# ── Sidebar ──────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🔔 Push Alerts Demo")
    st.caption("1-minute simulation · 24 hourly ticks")

    hour_lbl = f"{max(0,tick):02d}:00" if tick >= 0 else "—"
    st.markdown(f"**Simulation Hour:** `{hour_lbl}` ({tick+1}/{TOTAL_HOURS})")
    st.progress(max(0, (tick + 1) / TOTAL_HOURS))

    c1, c2, c3 = st.columns(3)
    with c1:
        if st.button("▶", use_container_width=True,
                     disabled=st.session_state.sim_running):
            st.session_state.sim_running = True
            if tick < 0 or tick >= TOTAL_HOURS - 1:
                st.session_state.sim_tick = -1
                st.session_state.alert_log = []
                st.session_state.fired_ids = set()
    with c2:
        if st.button("⏸", use_container_width=True,
                     disabled=not st.session_state.sim_running):
            st.session_state.sim_running = False
    with c3:
        if st.button("↻", use_container_width=True):
            st.session_state.sim_running = False
            st.session_state.sim_tick = -1
            st.session_state.alert_log = []
            st.session_state.fired_ids = set()
            st.rerun()

    with st.expander("## 📧 Email (Gmail SMTP)"):
        st.session_state.smtp["sender"]    = st.text_input("Sender Gmail",    st.session_state.smtp["sender"])
        st.session_state.smtp["password"]  = st.text_input("App Password",    st.session_state.smtp["password"], type="password")
        st.session_state.smtp["recipient"] = st.text_input("Recipient Email", st.session_state.smtp["recipient"])
        if st.session_state.smtp["sender"] and st.session_state.smtp["password"]:
            st.success("SMTP configured ✅")
        else:
            st.info("Enter Gmail + App Password to send real emails")

    st.markdown("#### 📋 Alert Rules")
    if not st.session_state.alert_rules:
        st.caption("Click 🔔 on any metric to add a rule.")
    for r in st.session_state.alert_rules:
        ic = {"critical": "🔴", "warning": "🟡", "info": "🔵"}.get(r["severity"], "⚪")
        st.caption(f"{ic} **{r['name']}** — {'ON' if r['enabled'] else 'OFF'}")

    st.markdown("---")
    st.markdown(f"#### 🚨 Alert Log ({len(st.session_state.alert_log)})")
    for a in reversed(st.session_state.alert_log[-20:]):
        cls = "alog crit" if a["severity"] == "critical" else "alog"
        st.markdown(
            f'<div class="{cls}"><b>{a["time"]}</b> — {a["name"]}: '
            f'{a["metric"]} = {a["current_fmt"]}</div>',
            unsafe_allow_html=True)


# ── Alert config dialog ─────────────────────────────────────────

def _rules_for(metric_key):
    """Return all rules for a given metric."""
    return [r for r in st.session_state.alert_rules if r["metric_key"] == metric_key]


def _new_rule_id():
    """Generate a unique rule ID."""
    if "rule_counter" not in st.session_state:
        st.session_state.rule_counter = 0
    st.session_state.rule_counter += 1
    return f"rule_{st.session_state.rule_counter}"


@st.dialog("Alert Rules", width="large")
def show_alert_config(metric_key):
    label = LABELS[metric_key]
    rules = _rules_for(metric_key)
    if "editing_rule_id" not in st.session_state:
        st.session_state.editing_rule_id = None
    editing_id = st.session_state.editing_rule_id

    # ══════════════════════════════════════════════════════════
    #  LIST VIEW — show all rules for this metric
    # ══════════════════════════════════════════════════════════
    if editing_id is None:
        st.markdown(f"### 🔔 Rules for: **{label}**")

        if not rules:
            st.info("No alert rules configured for this metric yet.")
        else:
            for r in rules:
                ic = {"critical":"🔴","warning":"🟡","info":"🔵"}.get(r["severity"],"⚪")
                status_label = "Enabled" if r["enabled"] else "Disabled"
                freq = FREQ_OPTIONS.get(r.get("frequency","hourly"), "Hourly")

                # Rule summary card
                rt_desc = ""
                if r["rule_type"] == "basic":
                    rt_desc = f'{r["condition"]} {fmt_val(r["threshold"], FMTS[metric_key])}'
                else:
                    ct = COMPARE_OPTIONS.get(r.get("compare_to","yesterday"), "Yesterday")
                    rt_desc = f'{r.get("compare_direction","below")} {ct} by {r.get("compare_margin",0)}%'

                with st.container(border=True):
                    c1, c2, c3, c4 = st.columns([5, 2, 1, 1])
                    with c1:
                        st.markdown(f"**{ic} {r['name']}**")
                        st.caption(f"{r['rule_type'].upper()} · {freq} · {rt_desc}")
                        if r.get("action_notes"):
                            st.caption(f"📝 {r['action_notes']}")
                    with c2:
                        st.caption(f"{status_label}")
                        if r.get("cooldown_hours", 0) > 0:
                            st.caption(f"⏳ {r['cooldown_hours']}h cooldown")
                    with c3:
                        if st.button("✏️", key=f"edit_{r['id']}", use_container_width=True):
                            st.session_state.editing_rule_id = r["id"]
                    with c4:
                        tog_label = "⏸" if r["enabled"] else "▶"
                        if st.button(tog_label, key=f"tog_{r['id']}", use_container_width=True):
                            r["enabled"] = not r["enabled"]
                            save_rules()

        st.markdown("")
        if st.button("➕  Add New Rule", type="primary", use_container_width=True):
            st.session_state.editing_rule_id = "new"
        return

    # ══════════════════════════════════════════════════════════
    #  EDITOR VIEW — add or edit a single rule
    # ══════════════════════════════════════════════════════════
    existing = None
    if editing_id != "new":
        existing = next((r for r in st.session_state.alert_rules
                         if r["id"] == editing_id), None)

    st.markdown(f"### {'Edit' if existing else 'New'} Rule — **{label}**")

    # ── Identity ──
    c_name, c_en = st.columns([4, 1])
    with c_name:
        name = st.text_input("Alert Name",
            existing["name"] if existing else f"{label} Alert",
            key=f"d_n_{metric_key}_{editing_id}")
    with c_en:
        enabled = st.checkbox("Enabled",
            existing["enabled"] if existing else True,
            key=f"d_e_{metric_key}_{editing_id}")

    # ── Schedule ──
    st.markdown("**Schedule**")
    sched_c1, sched_c2 = st.columns(2)
    with sched_c1:
        freq_keys = list(FREQ_OPTIONS.keys())
        freq_default = existing.get("frequency", "hourly") if existing else "hourly"
        frequency = st.selectbox("Check Frequency", freq_keys,
            index=freq_keys.index(freq_default),
            format_func=lambda x: FREQ_OPTIONS[x],
            key=f"d_freq_{metric_key}_{editing_id}")
    with sched_c2:
        cooldown = st.number_input("Cooldown (hours)",
            min_value=0, max_value=24,
            value=int(existing.get("cooldown_hours", 1)) if existing else 1,
            help="Suppress repeat alerts for this many hours after firing",
            key=f"d_cd_h_{metric_key}_{editing_id}")

    ah_c1, ah_c2 = st.columns(2)
    with ah_c1:
        active_start = st.number_input("Active from (hour)",
            min_value=0, max_value=23,
            value=int(existing.get("active_start", 0)) if existing else 0,
            help="Only evaluate this rule starting at this hour",
            key=f"d_as_{metric_key}_{editing_id}")
    with ah_c2:
        active_end = st.number_input("Active until (hour)",
            min_value=0, max_value=23,
            value=int(existing.get("active_end", 23)) if existing else 23,
            help="Stop evaluating after this hour (set both 0-23 for all day)",
            key=f"d_ae_{metric_key}_{editing_id}")

    st.markdown("---")

    # ── Condition ──
    st.markdown("**Condition**")
    rt_default = 0 if not existing or existing["rule_type"] == "basic" else 1
    rule_type = st.selectbox("Rule Type", ["basic", "advanced"],
        index=rt_default, format_func=lambda x: x.upper(),
        key=f"d_rt_{metric_key}_{editing_id}")

    cond = "above"; thr = 0.0
    compare_to = "yesterday"; compare_stat = "avg"; cd = "below"; cm = 10.0

    if rule_type == "basic":
        cond = st.selectbox("Condition", ["above", "below"],
            index=0 if not existing or existing.get("condition") == "above" else 1,
            key=f"d_c_{metric_key}_{editing_id}")
        default_thr = existing.get("threshold", 0) if existing else 0
        if default_thr == 0:
            mtype = TYPES[metric_key]
            rows = df_metrics[df_metrics["metric"] == metric_key]
            if mtype == "cum":
                default_thr = rows["today"].sum() * 0.5
            else:
                default_thr = rows["today"].mean() * (1.1 if cond == "above" else 0.9)
        thr = st.number_input("Threshold", value=float(default_thr),
            key=f"d_t_{metric_key}_{editing_id}")
        st.caption(f"Formatted: **{fmt_val(thr, FMTS[metric_key])}**")
    else:
        ct_keys = list(COMPARE_OPTIONS.keys())
        ct_default = existing.get("compare_to", "yesterday") if existing else "yesterday"
        compare_to = st.selectbox("Compare To", ct_keys,
            index=ct_keys.index(ct_default) if ct_default in ct_keys else 0,
            format_func=lambda x: COMPARE_OPTIONS[x],
            key=f"d_ct_{metric_key}_{editing_id}")

        if compare_to in ("avg_range", "median_range"):
            compare_stat = "avg" if compare_to == "avg_range" else "median"
            rc1, rc2 = st.columns(2)
            with rc1:
                st.text_input("Range Start", value="2025-01-08", disabled=True,
                    key=f"d_rs_{metric_key}_{editing_id}")
            with rc2:
                st.text_input("Range End", value="2025-01-14", disabled=True,
                    key=f"d_re_{metric_key}_{editing_id}")
            st.caption("Uses historical data from the specified period.")

        cd = st.selectbox("Alert When Value Is", ["below", "above"],
            format_func=lambda x: f"{'Below' if x=='below' else 'Above'} reference by margin",
            key=f"d_cd_{metric_key}_{editing_id}")
        cm = st.slider("Margin %", 0, 50,
            int(existing.get("compare_margin", 10)) if existing else 10,
            key=f"d_cm_{metric_key}_{editing_id}")

    st.markdown("---")

    # ── Response ──
    st.markdown("**Response**")
    resp_c1, resp_c2 = st.columns(2)
    with resp_c1:
        severity = st.selectbox("Severity", ["info", "warning", "critical"],
            index=["info","warning","critical"].index(
                existing.get("severity","warning")) if existing else 1,
            key=f"d_s_{metric_key}_{editing_id}")
    with resp_c2:
        notify = st.text_input("Recipient (blank = sidebar default)",
            existing.get("notify_email", "") if existing else "",
            key=f"d_em_{metric_key}_{editing_id}")

    escalation = st.text_input("Escalation Contact (optional)",
        existing.get("escalation_email", "") if existing else "",
        help="Secondary recipient if primary doesn't acknowledge",
        key=f"d_esc_{metric_key}_{editing_id}")

    action_notes = st.text_area("Action Notes",
        existing.get("action_notes", "") if existing else "",
        placeholder="e.g. Check payment gateway status, notify ops team in Slack #alerts",
        help="What should the operator do when this alert fires?",
        key=f"d_notes_{metric_key}_{editing_id}")

    # ── Action buttons ──
    st.markdown("")
    btn_c1, btn_c2, btn_c3 = st.columns([2, 2, 2])
    with btn_c1:
        if st.button("💾  Save", type="primary", use_container_width=True):
            rule_id = existing["id"] if existing else _new_rule_id()
            rule = dict(
                id=rule_id, metric_key=metric_key,
                name=name, enabled=enabled, rule_type=rule_type,
                frequency=frequency, cooldown_hours=cooldown,
                active_start=active_start, active_end=active_end,
                condition=cond, threshold=thr,
                compare_to=compare_to, compare_stat=compare_stat,
                compare_direction=cd, compare_margin=cm,
                severity=severity, notify_email=notify,
                escalation_email=escalation, action_notes=action_notes,
            )
            # Replace existing or append new
            st.session_state.alert_rules = [
                r for r in st.session_state.alert_rules
                if r["id"] != rule_id] + [rule]
            save_rules()
            st.session_state.editing_rule_id = None
            st.rerun()
    with btn_c2:
        if st.button("← Back", use_container_width=True):
            st.session_state.editing_rule_id = None
    with btn_c3:
        if existing and st.button("🗑 Delete", use_container_width=True):
            st.session_state.alert_rules = [
                r for r in st.session_state.alert_rules
                if r["id"] != existing["id"]]
            save_rules()
            st.session_state.editing_rule_id = None
            st.rerun()


# ── Metric card renderer ─────────────────────────────────────────
def has_rule(k):
    return any(r["metric_key"] == k and r["enabled"]
               for r in st.session_state.alert_rules)

def render_metric(key, col, orange_text=False):
    cur, prev = metric_value_at_tick(df_metrics, key, tick)
    f = FMTS[key]
    label = LABELS[key]
    delta = (cur - prev) / abs(prev) * 100 if prev else 0
    hr = f"{max(0,tick):02d}:15" if tick >= 0 else "--:--"
    ar = has_rule(key)
    rule_count = len(_rules_for(key))
    cls = "mc alert-on" if ar else "mc"
    vcls = "mc-val orange" if orange_text else "mc-val"
    dcls = "mc-up" if delta >= 0 else "mc-dn"
    arrow = "▲" if delta >= 0 else "▼"
    bell_label = f"🔔 {rule_count}" if rule_count > 0 else "🔔"
    with col:
        st.markdown(f'''<div class="{cls}">
<div class="mc-head"><span>{label} ⓘ</span><span>⏰ {hr}</span></div>
<div class="{vcls}">{fmt_val(cur, f)}</div>
<div class="{dcls}">{arrow} {abs(delta):.1f}% vs prev. ({fmt_val(prev, f)})</div>
</div>''', unsafe_allow_html=True)
        if st.button(bell_label, key=f"b_{key}", use_container_width=True):
            st.session_state.editing_rule_id = None  # start in list view
            show_alert_config(key)


# ══════════════════════════════════════════════════════════════════
#  HEADER
# ══════════════════════════════════════════════════════════════════
st.markdown('''<div class="hdr"><div class="hdr-inner">
<div><span style="font-size:1.4em;font-weight:700;">⬡ nexus</span>
<span style="margin-left:18px;font-size:1.05em;">Real-time Dashboard</span>
<span style="margin-left:6px;font-size:0.78em;opacity:.7;">Timezone UTC + 7</span></div>
<div style="font-size:.88em;">Currency 🇻🇳 <b>VND</b></div>
</div></div>''', unsafe_allow_html=True)

fc1, fc2, fc3 = st.columns([3, 2, 2])
with fc1:
    st.selectbox("Game name", ["Võ Lâm Truyền Kỳ MAX (XM...)"], disabled=True)
with fc2:
    st.text_input("Date", value="2025-01-15", disabled=True)
with fc3:
    st.markdown("")

st.warning("Important: Realtime data is currently delayed due to technical issues from the "
           "recent infrastructure migration. Our engineering team is actively working to "
           "resolve the problem and ensure data accuracy")

# ══════════════════════════════════════════════════════════════════
#  KEY METRICS
# ══════════════════════════════════════════════════════════════════
st.markdown("#### Key Metrics")
cols1 = st.columns(5)
for i, k in enumerate(KEY_ROW1):
    render_metric(k, cols1[i], orange_text=(k == "install"))

cols2 = st.columns(5)
for i, k in enumerate(KEY_ROW2):
    render_metric(k, cols2[i])
with cols2[4]:
    st.markdown('''<div class="mc" style="opacity:.5">
<div class="mc-head"><span>CCU ⓘ</span></div>
<div style="color:#9CA3AF;font-style:italic;padding:6px 0;font-size:.9em">
No setup found for this metric</div></div>''', unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════
#  TABS
# ══════════════════════════════════════════════════════════════════
tab_bp, tab_acq, tab_eng, tab_ig = st.tabs(
    ["Billing Payment", "Acquisition", "Engagement", "Ingame Monetization"])

with tab_bp:
    # Filter row (disabled)
    ff = st.columns(7)
    for i, lbl in enumerate(["Shop","Partner","Method","Payment country",
                              "Server","Product ID"]):
        with ff[i]:
            st.selectbox(lbl, ["All"], disabled=True, key=f"f_{i}")
    with ff[6]:
        st.text_input("Compare date", "2025-10-24", disabled=True, key="f_cmp")

    # ── LAYOUT: 2-col billing cards LEFT | Accumulated chart RIGHT
    col_cards, col_chart = st.columns([2, 3])

    with col_cards:
        for row_start in range(0, 6, 2):
            c1, c2 = st.columns(2)
            render_metric(BILLING_CARDS[row_start], c1)
            render_metric(BILLING_CARDS[row_start + 1], c2)

    with col_chart:
        st.markdown('<div class="chart-card"><div class="chart-title">'
                    'Accumulated By ⓘ</div>', unsafe_allow_html=True)
        acc_sel = st.radio("Metric", ["Gross Booking", "PU", "Success Trans"],
                           horizontal=True, key="acc_radio",
                           label_visibility="collapsed")
        col_map = {"Gross Booking": ("gb_today", "gb_comp"),
                   "PU": ("pu_today", "pu_comp"),
                   "Success Trans": ("st_today", "st_comp")}
        tcol, ccol = col_map[acc_sel]
        st_echarts(accumulated_line(df_acc[tcol].values, df_acc[ccol].values, tick),
                   height="380px", key=f"acc_{tick}")
        st.markdown('</div>', unsafe_allow_html=True)

    # ── CHARTS ROW 2: Hourly bar+line | Donut by shop
    st.markdown("---")
    ch1, ch2 = st.columns([3, 2])
    with ch1:
        st.markdown('<div class="chart-card"><div class="chart-title">'
                    'Hourly Gross Booking & Success Transaction ⓘ</div>',
                    unsafe_allow_html=True)
        st_echarts(hourly_bar_line(
            df_bar["gb_today"].values, df_bar["gb_comp"].values,
            df_bar["trans_today"].values, tick),
            height="340px", key=f"hbl_{tick}")
        st.markdown('</div>', unsafe_allow_html=True)

    with ch2:
        st.markdown('<div class="chart-card"><div class="chart-title">'
                    'Gross Booking Distribution By Shop ⓘ</div>',
                    unsafe_allow_html=True)
        cur_gb, _ = metric_value_at_tick(df_metrics, "billing_gb", tick)
        daily_gb = df_metrics[df_metrics["metric"] == "billing_gb"]["today"].sum()
        ratio = cur_gb / daily_gb if daily_gb > 0 else 0.01
        iap_v = float(df_donut_shop[df_donut_shop["channel"] == "IAP"]["value"].iloc[0]) * max(ratio, 0.01)
        web_v = float(df_donut_shop[df_donut_shop["channel"] == "WEB"]["value"].iloc[0]) * max(ratio, 0.01)
        st_echarts(donut_shop(iap_v, web_v), height="340px", key=f"ds_{tick}")
        st.markdown('</div>', unsafe_allow_html=True)

    # ── CHARTS ROW 3: Donut by method | Hourly stacked
    ch3, ch4 = st.columns(2)
    with ch3:
        st.markdown('<div class="chart-card"><div class="chart-title">'
                    'Gross Booking Distribution By Payment Method ⓘ</div>',
                    unsafe_allow_html=True)
        st_echarts(donut_payment(cur_gb, df_donut_method),
                   height="340px", key=f"dm_{tick}")
        st.markdown('</div>', unsafe_allow_html=True)

    with ch4:
        st.markdown('<div class="chart-card"><div class="chart-title">'
                    'Hourly Gross Booking Distribution By Payment Method ⓘ</div>',
                    unsafe_allow_html=True)
        st_echarts(hourly_stacked_method(df_stacked, tick),
                   height="340px", key=f"hsm_{tick}")
        st.markdown('</div>', unsafe_allow_html=True)

with tab_acq:
    st.info("Acquisition tab — available in full product.")
with tab_eng:
    st.info("Engagement tab — available in full product.")
with tab_ig:
    st.info("Ingame Monetization tab — available in full product.")


# ══════════════════════════════════════════════════════════════════
#  SIMULATION TICK ENGINE
# ══════════════════════════════════════════════════════════════════
if st.session_state.sim_running:
    new_tick = st.session_state.sim_tick + 1
    if new_tick >= TOTAL_HOURS:
        st.session_state.sim_running = False
        st.toast("Simulation complete — 24 hours in 1 minute!", icon="🏁")
    else:
        st.session_state.sim_tick = new_tick
        # Evaluate alert rules
        for rule in st.session_state.alert_rules:
            if not rule["enabled"]:
                continue
            fk = f"{rule['id']}_t{new_tick}"
            if fk in st.session_state.fired_ids:
                continue
            mk = rule["metric_key"]
            cv, _ = metric_value_at_tick(df_metrics, mk, new_tick)
            result = evaluate_rule(rule, cv, df_metrics, new_tick,
                                   fired_ids=st.session_state.fired_ids)
            if result:
                st.session_state.fired_ids.add(fk)
                result["recipient"] = (rule.get("notify_email")
                                       or st.session_state.smtp.get("recipient", ""))
                st.session_state.alert_log.append(result)
                smtp = st.session_state.smtp
                if smtp["sender"] and smtp["password"] and result["recipient"]:
                    ok, msg = send_alert_email(smtp, result)
                    st.toast(f"📧 {'Sent' if ok else msg}: {result['name']}",
                             icon="✅" if ok else "❌")
                else:
                    st.toast(f"🚨 {result['name']}: {result['metric']} = "
                             f"{result['current_fmt']}", icon="⚠️")
        time.sleep(TICK_INTERVAL)
        st.rerun()
