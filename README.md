# Push Alerts Demo — Nexus Real-time Dashboard

Real-time game operations dashboard with intelligent alert system. Simulates 24 hours of metrics in 1 minute with configurable multi-rule alerts, cooldown periods, active hours, and email notifications.

## Features

- **Real-time Simulation**: 24-hour day compressed into 60 seconds (2.5s per hour)
- **Multi-Rule Alerts**: Configure multiple alert rules per metric with unique conditions
- **Smart Scheduling**: Cooldown periods, active hours (including midnight wrap), frequency options (15min/hourly/daily)
- **Advanced Conditions**: Basic thresholds or comparison to yesterday/last week/avg/median
- **Action Notes**: Operator guidance embedded in alerts
- **Email Notifications**: Gmail SMTP integration with HTML formatting
- **Persistent Storage**: Rules saved to JSON, reload across sessions
- **97 Unit Tests**: Comprehensive test coverage for all alert logic

## Quick Start

### Local Development

```bash
# 1. Clone and setup
git clone <your-repo-url>
cd Dashboard-AutoAlert

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Generate simulation data
python generate_data.py

# 5. Run app
streamlit run app.py --server.port 8503
```

Open **http://localhost:8503**

### Run Tests

```bash
python test_alerts.py
# Expected: 97 passed, 0 failed
```

## Deployment to Streamlit Cloud

### 1. Prepare Repository

```bash
# Add all files
git add .
git commit -m "Initial commit"
git push origin main
```

### 2. Deploy on Streamlit Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io)
2. Click **New app**
3. Select your repository and branch
4. Set **Main file path**: `app.py`
5. Click **Deploy**

### 3. Configure Secrets (Optional - for Email Alerts)

In Streamlit Cloud dashboard:
1. Go to **App settings** → **Secrets**
2. Add your SMTP credentials:

```toml
[smtp]
server = "smtp.gmail.com"
port = 587
sender = "your-email@gmail.com"
password = "your-app-password"
recipient = "alerts@example.com"
```

**Get Gmail App Password:**
- Visit https://myaccount.google.com/security
- Enable 2-Step Verification
- Go to App Passwords → Generate for "Mail"
- Copy the 16-character password

### 4. Update App to Use Secrets (if using email)

Add to `app.py` after session state init:

```python
# Load SMTP from secrets if available
if "smtp" in st.secrets:
    st.session_state.smtp.update({
        "server": st.secrets.smtp.get("server", "smtp.gmail.com"),
        "port": st.secrets.smtp.get("port", 587),
        "sender": st.secrets.smtp.get("sender", ""),
        "password": st.secrets.smtp.get("password", ""),
        "recipient": st.secrets.smtp.get("recipient", ""),
    })
```

## Project Structure

```
Dashboard-AutoAlert/
├── app.py                  # Main Streamlit app
├── alert_logic.py          # Pure alert evaluation logic (no Streamlit)
├── charts.py               # ECharts option builders
├── generate_data.py        # Pre-generate CSV simulation data
├── test_alerts.py          # 97 unit tests
├── requirements.txt        # Python dependencies
├── .streamlit/
│   ├── config.toml         # Force light theme
│   └── secrets.toml.example # SMTP template
├── data/
│   ├── metrics.csv         # 15 metrics × 24 hours
│   ├── hourly_bar.csv      # Hourly bar+line chart data
│   ├── accumulated.csv     # Cumulative line chart data
│   ├── donut_shop.csv      # Shop distribution
│   ├── donut_method.csv    # Payment method distribution
│   ├── hourly_method.csv   # Hourly stacked area
│   └── alert_rules.json    # Persisted alert rules (auto-created)
└── README.md
```

## Alert System Architecture

### Data Model

Each rule has:
- **Identity**: `id`, `name`, `metric_key`, `enabled`
- **Schedule**: `frequency` (15min/hourly/daily), `cooldown_hours`, `active_start`, `active_end`
- **Condition**: `rule_type` (basic/advanced), threshold or comparison settings
- **Response**: `severity`, `notify_email`, `escalation_email`, `action_notes`

### Evaluation Flow

1. **Frequency Gate**: Check if rule should run at this tick (15min/hourly/daily)
2. **Active Hours**: Skip if outside configured hours (supports midnight wrap)
3. **Cooldown**: Skip if fired within cooldown window
4. **Condition Check**: Evaluate threshold or comparison
5. **Alert**: Log to sidebar, send email (if configured)

### Persistence

- **Save**: On rule create/edit/delete/toggle
- **Load**: On app startup from `data/alert_rules.json`
- **Format**: JSON with `rules` array and `rule_counter`

## Metrics Tracked

| Metric | Type | Format |
|--------|------|--------|
| Gross Booking | Cumulative | Millions |
| Install | Cumulative | Millions |
| NRU | Cumulative | Thousands |
| CVR% | Rate | Percent |
| DAU | Rate | Thousands |
| Ingame Revenue | Cumulative | Millions |
| PU | Cumulative | Thousands |
| RR1% | Rate | Percent |
| NPU | Cumulative | Thousands |
| AOV | Rate | Thousands |
| ARPPU | Rate | Thousands |
| Success Trans | Cumulative | Count |
| Frequency | Rate | Float |

## Tech Stack

- **Streamlit** 1.41.1 — Web framework
- **streamlit-echarts** 0.4.0 — Interactive charts
- **Pandas** 2.2.3 — Data manipulation
- **NumPy** 2.2.1 — Numerical operations

## License

MIT

## Support

For issues or questions, open an issue on GitHub.
