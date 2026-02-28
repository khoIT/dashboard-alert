"""charts.py — ECharts option builders for the Nexus dashboard mockup."""

HOURS = [f"{h:02d}:00" for h in range(24)]

# Colours matching the original mockup exactly
BLUE   = "#3B82F6"
GREEN  = "#52C41A"
ORANGE = "#F97316"
GOLD   = "#FAAD14"
PURPLE = "#A855F7"
CORAL  = "#F97066"
GREY   = "#D1D5DB"

TODAY_LBL   = "2025-10-25"
COMPARE_LBL = "2025-10-24"


def accumulated_line(today_cum, compare_cum, tick):
    n = tick + 1 if tick >= 0 else 0
    vis = today_cum[:n].tolist() + [None] * (24 - n)
    return {
        "backgroundColor": "#FFFFFF",
        "tooltip": {"trigger": "axis"},
        "legend": {"data": [f"Current date {TODAY_LBL}", f"Compare date {COMPARE_LBL}"],
                   "bottom": 0, "textStyle": {"fontSize": 11, "color": "#374151"}},
        "grid": {"left": "10%", "right": "4%", "top": "6%", "bottom": "16%"},
        "xAxis": {"type": "category", "data": HOURS, "boundaryGap": False,
                  "axisLabel": {"color": "#6B7280"}},
        "yAxis": {"type": "value", "axisLabel": {"color": "#6B7280"}},
        "series": [
            {"name": f"Current date {TODAY_LBL}", "type": "line", "data": vis,
             "lineStyle": {"color": BLUE, "width": 2}, "itemStyle": {"color": BLUE},
             "smooth": True, "connectNulls": False},
            {"name": f"Compare date {COMPARE_LBL}", "type": "line",
             "data": compare_cum.tolist(),
             "lineStyle": {"color": GREEN, "width": 2, "type": "dashed"},
             "itemStyle": {"color": GREEN}, "smooth": True},
        ],
    }


def hourly_bar_line(gb_today, gb_comp, trans_today, tick):
    n = tick + 1 if tick >= 0 else 0
    tb = gb_today[:n].tolist() + [None] * (24 - n)
    tl = trans_today[:n].tolist() + [None] * (24 - n)
    return {
        "backgroundColor": "#FFFFFF",
        "tooltip": {"trigger": "axis"},
        "legend": {"data": [f"Gross Booking {TODAY_LBL}", f"Gross Booking {COMPARE_LBL}",
                            f"Transaction {TODAY_LBL}"],
                   "bottom": 0, "textStyle": {"fontSize": 10, "color": "#374151"}},
        "grid": {"left": "8%", "right": "8%", "top": "6%", "bottom": "18%"},
        "xAxis": {"type": "category", "data": HOURS,
                  "axisLabel": {"color": "#6B7280"}},
        "yAxis": [
            {"type": "value", "name": "Gross Booking", "position": "left",
             "nameTextStyle": {"color": "#374151"}, "axisLabel": {"color": "#6B7280"}},
            {"type": "value", "name": "Transaction", "position": "right",
             "nameTextStyle": {"color": ORANGE}, "axisLabel": {"color": ORANGE}},
        ],
        "series": [
            {"name": f"Gross Booking {TODAY_LBL}", "type": "bar", "data": tb,
             "itemStyle": {"color": BLUE}, "barGap": "0%"},
            {"name": f"Gross Booking {COMPARE_LBL}", "type": "bar",
             "data": gb_comp.tolist(), "itemStyle": {"color": GREEN}},
            {"name": f"Transaction {TODAY_LBL}", "type": "line", "yAxisIndex": 1,
             "data": tl, "lineStyle": {"color": ORANGE, "width": 2},
             "itemStyle": {"color": ORANGE}, "smooth": True},
        ],
    }


def donut_shop(iap_val, web_val):
    total = iap_val + web_val
    if total <= 0:
        ip, wp, tl = 19.7, 80.3, "0"
    else:
        ip = iap_val / total * 100
        wp = web_val / total * 100
        tl = f"{total:,.0f}"
    return {
        "backgroundColor": "#FFFFFF",
        "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
        "legend": {"orient": "vertical", "right": "2%", "top": "center",
                   "textStyle": {"fontSize": 11, "color": "#374151"}},
        "series": [{
            "type": "pie", "radius": ["45%", "70%"], "center": ["38%", "50%"],
            "avoidLabelOverlap": True,
            "label": {"show": True, "position": "center",
                      "formatter": f"Total\n{tl}", "fontSize": 13,
                      "fontWeight": "bold", "color": "#111827"},
            "emphasis": {"label": {"show": True, "fontSize": 15}},
            "data": [
                {"value": max(round(iap_val), 0),
                 "name": f"IAP ({ip:.1f}%)\n{max(round(iap_val),0):,}",
                 "itemStyle": {"color": GOLD}},
                {"value": max(round(web_val), 0),
                 "name": f"WEB ({wp:.1f}%)\n{max(round(web_val),0):,}",
                 "itemStyle": {"color": BLUE}},
            ],
        }],
    }


def donut_payment(total_gb, method_df):
    colors = [BLUE, PURPLE, CORAL, GOLD]
    items = []
    for i, row in method_df.iterrows():
        val = total_gb * row["pct"] / 100
        items.append({"value": round(val),
                      "name": f"{row['method']}\n{row['pct']:.1f}%",
                      "itemStyle": {"color": colors[i % len(colors)]}})
    tl = f"{total_gb:,.0f}" if total_gb > 0 else "0"
    return {
        "backgroundColor": "#FFFFFF",
        "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
        "legend": {"orient": "vertical", "right": "0%", "top": "center",
                   "textStyle": {"fontSize": 10, "color": "#374151"}},
        "series": [{
            "type": "pie", "radius": ["42%", "68%"], "center": ["35%", "50%"],
            "avoidLabelOverlap": True,
            "label": {"show": True, "position": "center",
                      "formatter": f"Total\n{tl}", "fontSize": 13,
                      "fontWeight": "bold", "color": "#111827"},
            "emphasis": {"label": {"show": True, "fontSize": 15}},
            "data": items,
        }],
    }


def hourly_stacked_method(stacked_df, tick):
    categories = stacked_df["method"].unique().tolist()
    colors = [BLUE, PURPLE, CORAL, GOLD]
    n = tick + 1 if tick >= 0 else 0
    series = []
    for ci, cat in enumerate(categories):
        cat_data = stacked_df[stacked_df["method"] == cat]["pct"].tolist()
        vals = cat_data[:n] + [None] * (24 - n)
        series.append({
            "name": cat, "type": "bar", "stack": "pct", "data": vals,
            "itemStyle": {"color": colors[ci % len(colors)]},
            "emphasis": {"focus": "series"},
        })
    return {
        "backgroundColor": "#FFFFFF",
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
        "legend": {"bottom": 0, "textStyle": {"fontSize": 10, "color": "#374151"}},
        "grid": {"left": "6%", "right": "4%", "top": "6%", "bottom": "18%"},
        "xAxis": {"type": "category", "data": HOURS,
                  "axisLabel": {"color": "#6B7280"}},
        "yAxis": {"type": "value", "max": 100,
                  "axisLabel": {"formatter": "{value}%", "color": "#6B7280"}},
        "series": series,
    }
