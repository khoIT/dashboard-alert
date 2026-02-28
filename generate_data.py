"""
generate_data.py — Pre-generate all simulation data to CSV files.
Run once:  python generate_data.py
Creates data/ folder with CSV files for each metric and chart.
"""
import numpy as np
import pandas as pd
import os

TOTAL_HOURS = 24
HOURS = [f"{h:02d}:00" for h in range(TOTAL_HOURS)]
OUT_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(OUT_DIR, exist_ok=True)

# ── Hourly distribution patterns (normalised to sum=1) ───────────
_ACT = np.array([.008,.004,.003,.002,.003,.008,.020,.035,.055,.070,.078,.085,
                  .088,.072,.058,.052,.055,.063,.075,.083,.088,.068,.048,.022])
ACTIVITY = _ACT / _ACT.sum()

_PAY = np.array([.005,.003,.002,.001,.002,.005,.012,.022,.038,.055,.068,.078,
                  .082,.068,.052,.048,.052,.060,.072,.088,.098,.078,.058,.028])
PAYMENT = _PAY / _PAY.sum()


def gen_cum(daily_total, pattern, seed, anomalies=None):
    """Generate 24 hourly increments that sum to daily_total."""
    rng = np.random.RandomState(seed)
    h = daily_total * pattern
    noise = rng.normal(0, 0.05 * np.mean(h), TOTAL_HOURS)
    h = np.maximum(h + noise, 0)
    if anomalies:
        for hr, factor in anomalies.items():
            h[int(hr)] *= factor
    h = h / h.sum() * daily_total
    return h


def gen_rate(base, amplitude, pattern, seed, anomalies=None):
    """Generate 24 hourly point-in-time values fluctuating around base."""
    rng = np.random.RandomState(seed)
    deviation = (pattern - pattern.mean()) / (pattern.max() - pattern.min() + 1e-9)
    h = base + amplitude * deviation
    noise = rng.normal(0, 0.015 * abs(base), TOTAL_HOURS)
    h = h + noise
    if anomalies:
        for hr, delta in anomalies.items():
            h[int(hr)] += delta
    return h


# ══════════════════════════════════════════════════════════════════
#  KEY METRICS — matching mockup exactly
#  "daily" = full-day accumulated value shown in mockup
#  "comp"  = comparison value (yesterday)
# ══════════════════════════════════════════════════════════════════
METRIC_DEFS = {
    # Key Row 1
    "gross_booking":  {"type":"cum","daily":40_100_000,   "comp":80_330_000,   "pat":"pay","seed":101,"anom":{14:0.25,15:0.30}},
    "install":        {"type":"cum","daily":40_100_000,   "comp":36_430_000,   "pat":"act","seed":102,"anom":{8:2.8,9:2.2}},
    "nru":            {"type":"cum","daily":23_200,       "comp":21_100,       "pat":"act","seed":103,"anom":{}},
    "cvr_pct":        {"type":"rate","base":87.3,"amp":5, "comp_v":79.3,       "pat":"act","seed":104,"anom":{}},
    "dau":            {"type":"rate","base":10_100,"amp":2000,"comp_v":20_200,  "pat":"act","seed":105,"anom":{}},
    # Key Row 2
    "ingame_revenue": {"type":"cum","daily":29_100_000,   "comp":58_200_000,   "pat":"pay","seed":106,"anom":{}},
    "pu_key":         {"type":"cum","daily":10_100,       "comp":9_330,        "pat":"pay","seed":107,"anom":{}},
    "rr1_pct":        {"type":"rate","base":33.3,"amp":3, "comp_v":37.0,       "pat":"act","seed":108,"anom":{15:-8}},
    "npu":            {"type":"cum","daily":210_100,      "comp":190_900,      "pat":"act","seed":109,"anom":{}},
    # Billing Payment cards
    "billing_gb":     {"type":"cum","daily":1_200_000_000,"comp":2_400_000_000,"pat":"pay","seed":201,"anom":{14:0.25,15:0.30}},
    "aov":            {"type":"rate","base":23_200,"amp":3000,"comp_v":21_100,  "pat":"pay","seed":202,"anom":{}},
    "billing_pu":     {"type":"cum","daily":6_329,        "comp":5_750,        "pat":"pay","seed":203,"anom":{}},
    "arppu":          {"type":"rate","base":23_200,"amp":3000,"comp_v":21_100,  "pat":"pay","seed":204,"anom":{}},
    "success_trans":  {"type":"cum","daily":5_473,        "comp":4_970,        "pat":"pay","seed":205,"anom":{19:0.05}},
    "frequency":      {"type":"rate","base":12.6,"amp":2, "comp_v":25.2,       "pat":"pay","seed":206,"anom":{}},
}

rows = []
for key, m in METRIC_DEFS.items():
    pat = PAYMENT if m["pat"] == "pay" else ACTIVITY
    if m["type"] == "cum":
        today  = gen_cum(m["daily"], pat, m["seed"],     m.get("anom"))
        comp   = gen_cum(m["comp"],  pat, m["seed"]+500)
    else:
        today  = gen_rate(m["base"], m["amp"], pat, m["seed"],     m.get("anom"))
        comp   = gen_rate(m.get("comp_v", m["base"]), m["amp"], pat, m["seed"]+500)
    for h in range(TOTAL_HOURS):
        rows.append({"metric": key, "hour": h, "today": today[h], "compare": comp[h]})

df_metrics = pd.DataFrame(rows)
df_metrics.to_csv(os.path.join(OUT_DIR, "metrics.csv"), index=False)
print(f"  metrics.csv — {len(df_metrics)} rows")

# ══════════════════════════════════════════════════════════════════
#  CHART DATA — Hourly Gross Booking & Success Transaction
#  Values in MILLIONS matching the bar chart in mockup (max ~300)
# ══════════════════════════════════════════════════════════════════
gb_today = np.array([80,100,150,170,200,190,210,260,280,250,270,220,
                     200,180,160,140,130,120,110,90,70,50,30,15], dtype=float)
gb_comp  = np.array([70,90,120,150,170,200,210,240,230,250,260,215,
                     195,170,155,145,135,125,105,95,75,55,35,18], dtype=float)
trans_today = np.array([30,40,50,55,65,60,70,85,95,90,105,80,
                        120,75,70,60,55,50,45,40,35,28,22,12], dtype=float)

df_bar = pd.DataFrame({"hour": HOURS, "gb_today": gb_today, "gb_comp": gb_comp,
                        "trans_today": trans_today})
df_bar.to_csv(os.path.join(OUT_DIR, "hourly_bar.csv"), index=False)
print(f"  hourly_bar.csv — {len(df_bar)} rows")

# ══════════════════════════════════════════════════════════════════
#  CHART DATA — Accumulated By (cumulative line chart, in thousands)
#  Matching mockup: max ~30,000 at end of day
# ══════════════════════════════════════════════════════════════════
acc_gb_today = np.array([200,600,1100,1800,2800,3800,5000,7000,9500,11500,14000,16000,
                         18000,19800,21500,23000,24500,25800,27000,28200,29200,29800,30100,30200], dtype=float)
acc_gb_comp  = np.array([150,500,900,1500,2400,3500,5000,7200,9200,11200,13800,15800,
                         18000,20000,22000,23800,25200,26800,28000,29000,29800,30200,30500,30600], dtype=float)

acc_pu_today  = np.cumsum(gen_cum(6329, PAYMENT, seed=301))
acc_pu_comp   = np.cumsum(gen_cum(5750, PAYMENT, seed=302))
acc_st_today  = np.cumsum(gen_cum(5473, PAYMENT, seed=303, anomalies={19:0.05}))
acc_st_comp   = np.cumsum(gen_cum(4970, PAYMENT, seed=304))

df_acc = pd.DataFrame({
    "hour": HOURS,
    "gb_today": acc_gb_today, "gb_comp": acc_gb_comp,
    "pu_today": acc_pu_today, "pu_comp": acc_pu_comp,
    "st_today": acc_st_today, "st_comp": acc_st_comp,
})
df_acc.to_csv(os.path.join(OUT_DIR, "accumulated.csv"), index=False)
print(f"  accumulated.csv — {len(df_acc)} rows")

# ══════════════════════════════════════════════════════════════════
#  CHART DATA — Donut: Distribution By Shop
# ══════════════════════════════════════════════════════════════════
df_shop = pd.DataFrame([
    {"channel":"IAP",  "value":71_300_000,  "pct":19.7},
    {"channel":"WEB",  "value":291_300_000, "pct":80.3},
])
df_shop.to_csv(os.path.join(OUT_DIR, "donut_shop.csv"), index=False)
print(f"  donut_shop.csv")

# ══════════════════════════════════════════════════════════════════
#  CHART DATA — Donut: Distribution By Payment Method
# ══════════════════════════════════════════════════════════════════
df_method = pd.DataFrame([
    {"method":"Apple Store",       "pct":45.0},
    {"method":"Google Play Store", "pct":32.0},
    {"method":"Credit/Debit",      "pct":15.0},
    {"method":"QR Code Payment",   "pct": 8.0},
])
df_method.to_csv(os.path.join(OUT_DIR, "donut_method.csv"), index=False)
print(f"  donut_method.csv")

# ══════════════════════════════════════════════════════════════════
#  CHART DATA — Hourly stacked bar: By Payment Method (%)
# ══════════════════════════════════════════════════════════════════
np.random.seed(777)
base_pcts = np.array([45, 32, 15, 8], dtype=float)
methods = ["Apple Store", "Google Play Store", "Credit/Debit (Web)", "QR Code Payment"]
stacked_rows = []
for h in range(TOTAL_HOURS):
    noise = np.random.normal(0, 3, 4)
    row = np.maximum(base_pcts + noise, 1)
    row = row / row.sum() * 100
    for i, m in enumerate(methods):
        stacked_rows.append({"hour": HOURS[h], "method": m, "pct": round(row[i], 1)})

df_stacked = pd.DataFrame(stacked_rows)
df_stacked.to_csv(os.path.join(OUT_DIR, "hourly_method.csv"), index=False)
print(f"  hourly_method.csv — {len(df_stacked)} rows")

# ══════════════════════════════════════════════════════════════════
#  METRIC METADATA (for rendering)
# ══════════════════════════════════════════════════════════════════
meta_rows = []
for key, m in METRIC_DEFS.items():
    meta_rows.append({
        "key": key,
        "type": m["type"],
        "daily": m.get("daily", m.get("base", 0)),
        "comp": m.get("comp", m.get("comp_v", 0)),
    })
df_meta = pd.DataFrame(meta_rows)
df_meta.to_csv(os.path.join(OUT_DIR, "metric_meta.csv"), index=False)
print(f"  metric_meta.csv")

print("\n✅ All data generated in data/ folder")
