# 📊 Stock Scout Cloud

**A production-ready Indian equity screener, news aggregator, and trade tracker.**

> ⚠️ Decision-support only. Not financial advice. No guarantees.

---

## What It Does

| Feature | Description |
|---------|-------------|
| 🏆 Top Candidates | Top 10–30 stocks ranked by composite score (trend + momentum + RSI + MACD + volume) |
| 🔎 Stock Detail | Per-stock technical signals, fundamentals, live news, sentiment, AI research |
| 🧾 My Trades | Log real/paper trades, track actual vs expected P&L, snapshot history charts |
| ⭐ Watchlist | Save any symbol to a persistent cloud watchlist |
| 📈 Market Overview | Score distributions, RSI heatmap, top movers, scatter analysis |

---

## ✅ Complete Step-by-Step Setup

### Step 0 — Prerequisites

- Python 3.10 or higher
- Git
- A free [Supabase account](https://supabase.com)
- A free [Streamlit Community Cloud account](https://share.streamlit.io) (for deployment)

---

### Step 1 — Create Supabase Project

1. Go to [supabase.com](https://supabase.com) → **New Project**
2. Choose a name (e.g., `stock-scout`) and a strong password
3. Wait ~2 minutes for the project to initialize
4. Go to **Settings → API** and copy:
   - `Project URL` → this is your `SUPABASE_URL`
   - `anon public` key → this is your `SUPABASE_ANON_KEY`

---

### Step 2 — Run the Database Schema

1. In your Supabase project → **SQL Editor → New Query**
2. Open `supabase_schema.sql` from this repo
3. Paste the entire contents and click **Run**
4. You should see: `Success. No rows returned.`

This creates 4 tables (`profiles`, `trades`, `trade_snapshots`, `watchlist`) with:
- Full RLS (Row Level Security) — each user only sees their own data
- Indexes for fast queries
- Unique constraint on watchlist to prevent duplicates

---

### Step 3 — Enable Supabase Email Auth

1. Supabase Dashboard → **Authentication → Settings**
2. Under "Email" make sure **Enable email confirmations** is ON
3. Under "Email Templates" → confirm the Magic Link template looks correct
4. Set your **Site URL** to your Streamlit app URL (or `http://localhost:8501` for local dev)
5. Add `http://localhost:8501` and your Streamlit Cloud URL to **Redirect URLs**

---

### Step 4 — Clone and Set Up Locally

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/stock-scout-cloud.git
cd stock-scout-cloud

# Create virtual environment
python -m venv venv
source venv/bin/activate      # Mac/Linux
# venv\Scripts\activate       # Windows

# Install dependencies
pip install -r requirements.txt
```

---

### Step 5 — Configure Secrets (Local)

Create `.streamlit/secrets.toml`:

```toml
# Required
SUPABASE_URL      = "https://YOUR_PROJECT_ID.supabase.co"
SUPABASE_ANON_KEY = "eyJhbGciOi..."

# Optional — add at least ONE for AI research
ANTHROPIC_API_KEY  = "sk-ant-..."        # Recommended: cheapest + best
ANTHROPIC_MODEL    = "claude-haiku-4-5-20251001"

# OPENAI_API_KEY  = "sk-..."
# OPENAI_MODEL    = "gpt-4o-mini"

# PERPLEXITY_API_KEY = "pplx-..."
# PERPLEXITY_MODEL   = "sonar-pro"
```

> **Never commit `secrets.toml` to Git!** It's already in `.gitignore`.

---

### Step 6 — Run Locally

```bash
streamlit run app.py
```

Open `http://localhost:8501`

**First run takes ~60–90 seconds** to:
1. Download the Nifty 50 + Midcap 150 ticker list
2. Fetch 280 days of daily price history for ~150–200 symbols
3. Compute all technical signals

Subsequent runs use 4-hour cache — much faster.

---

### Step 7 — Deploy to Streamlit Community Cloud (Free)

1. Push your repo to GitHub:
```bash
git init
git add .
git commit -m "Initial commit"
git remote add origin https://github.com/YOUR_USERNAME/stock-scout-cloud.git
git push -u origin main
```

2. Go to [share.streamlit.io](https://share.streamlit.io) → **New app**
3. Connect your GitHub repo
4. Set **Main file path**: `app.py`
5. Click **Advanced settings → Secrets** and paste:

```toml
SUPABASE_URL      = "https://YOUR_PROJECT_ID.supabase.co"
SUPABASE_ANON_KEY = "eyJhbGciOi..."

# Optional LLM keys
ANTHROPIC_API_KEY  = "sk-ant-..."
```

6. Click **Deploy** — takes 2–3 minutes

---

### Step 8 — First Login Flow

1. Open the app → sidebar → enter your email → click **Send Magic Link**
2. Check your email → click the magic link
3. The magic link URL looks like:
   ```
   https://yourapp.streamlit.app/?access_token=eyJ...&token_type=bearer
   ```
4. Copy the value after `access_token=` (up to `&`)
5. Paste it in the **Access token** field in the sidebar
6. Click **Sign in with token**

---

## 📁 File Structure

```
stock-scout-cloud/
├── app.py                    # Main Streamlit app (5 tabs)
├── requirements.txt          # Pinned Python dependencies
├── supabase_schema.sql       # Database schema (run once in Supabase)
├── README.md
├── .streamlit/
│   ├── config.toml           # Dark theme config
│   └── secrets.toml          # Local secrets (NOT committed)
├── data/
│   └── tickers.csv           # Auto-populated on first run
└── src/
    ├── __init__.py
    ├── utils.py              # Shared utilities
    ├── storage.py            # Supabase CRUD operations
    ├── auth_ui.py            # Login/logout sidebar widget
    ├── tickers.py            # Nifty universe builder (with fallbacks)
    ├── prices.py             # yfinance price fetcher (robust)
    ├── signals.py            # Technical scoring engine
    ├── news.py               # GDELT + Google News + ET RSS
    └── llm_research.py       # AI research (Anthropic/OpenAI/Perplexity)
```

---

## 🔢 Scoring System (Transparent)

| Component | Max Points | Logic |
|-----------|-----------|-------|
| Short trend (Price > EMA10 > EMA20) | +10 | Trend alignment |
| Medium trend (EMA20 > EMA50) | +20 | Structural uptrend |
| Long trend (Price > EMA200) | +10 | Bull market context |
| EMA slope bonus | +15 | Accelerating trend |
| 7D momentum | +15 | Recent price action |
| 14D momentum | +10 | Two-week trend |
| 30D momentum | +15 | Monthly trend |
| RSI sweet spot (45–65) | +8 | Not over/underbought |
| MACD histogram positive | +8 | Bullish divergence |
| Volume surge (>1.5x avg) | +15 | Institutional buying |
| Volume trend rising | +3 | Sustained interest |
| 52W high proximity | +5 | Strength confirmation |
| **Penalties** | | |
| ATR% > 7% | –15 | High volatility risk |
| ATR% > 5% | –5 | Moderate volatility |
| RSI > 75 | –8 | Overbought |
| Below-average volume | –5 | Weak conviction |
| Near 52W low | –5 | Downtrend |

**Maximum score: 100**

---

## 🔑 API Keys — Where to Get Them

| Key | Where | Cost |
|-----|-------|------|
| `ANTHROPIC_API_KEY` | [console.anthropic.com](https://console.anthropic.com) | ~$0.001 per research report |
| `OPENAI_API_KEY` | [platform.openai.com](https://platform.openai.com) | ~$0.002 per report |
| `PERPLEXITY_API_KEY` | [perplexity.ai/settings](https://perplexity.ai/settings) | ~$0.005 per report |

Anthropic Claude Haiku is the cheapest and most reliable option.

---

## 🛠️ Troubleshooting

### Signals are empty / "No data"
- Check internet connection
- yfinance may be rate-limited — wait 5 minutes and retry
- Try reducing Universe Size to 50 in the sidebar

### Login not working
- Ensure your Supabase site URL and redirect URL match your app URL
- Check spam folder for magic link email
- Make sure Supabase email auth is enabled

### "Supabase not configured"
- Check that `SUPABASE_URL` and `SUPABASE_ANON_KEY` are set in secrets
- Both keys must be present; neither can be empty

### Nifty indices CSV fails to load
- The app has a hardcoded fallback of 100 symbols
- This is expected behaviour on some cloud deployments (network restrictions)

### LLM research fails
- Verify your API key is correct
- Check usage limits on your API account
- The app tries all 3 providers in sequence before giving up

---

## ⚖️ Legal Disclaimer

This software is for **educational and decision-support purposes only**.
It does **not** constitute financial advice. Past screening signals do **not**
guarantee future returns. Always consult a SEBI-registered investment advisor
before making investment decisions. The authors accept no liability for any
trading losses.
