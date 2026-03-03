"""
Stock Scout Cloud — Daily Screener + News + Trade Tracker
Production-ready. No intraday. Close-to-close only.
"""
from __future__ import annotations

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path
from datetime import date, timedelta

from src.auth_ui import login_box
from src.storage import (
    insert_trade, list_trades, update_trade_status, delete_trade,
    add_snapshot, list_snapshots,
    add_to_watchlist, list_watchlist, remove_watchlist_item, sb,
)
from src.tickers import build_universe_200, get_sector_map
from src.prices import fetch_daily_history, fetch_last_close, fetch_quote_info
from src.signals import compute_scores
from src.news import fetch_news_for_symbol, risk_flags_from_headlines, sentiment_score
from src.llm_research import research_summary, llm_available

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Stock Scout Cloud",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Paths ────────────────────────────────────────────────────────────────────
DATA_DIR     = Path("data")
DATA_DIR.mkdir(exist_ok=True)
TICKERS_PATH = DATA_DIR / "tickers.csv"

# ── CSS ──────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
.metric-card {
    background: #1E2130;
    border-radius: 10px;
    padding: 12px 16px;
    margin: 4px 0;
}
.flag-high   { color: #FF4B4B; font-weight: bold; }
.flag-medium { color: #FFA500; font-weight: bold; }
.flag-low    { color: #00CC88; }
.score-badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 12px;
    font-weight: bold;
    font-size: 14px;
}
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.title("📊 Stock Scout Cloud")
st.caption("Decision-support only — no guarantees. All outputs are research signals, not financial advice.")

# ── Auth sidebar ─────────────────────────────────────────────────────────────
login_box()
user = st.session_state.get("user")

# ── Sidebar controls ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("---")
    st.subheader("⚙️ Screener Settings")
    top_n          = st.slider("Top N candidates", 5, 30, 10)
    universe_cap   = st.slider("Universe size", 50, 200, 150, step=10,
                                help="Smaller = faster. 150 recommended.")
    use_sectors    = st.checkbox("Sector diversification (max 3 per sector)", value=True)
    refresh_btn    = st.button("🔄 Force refresh signals", use_container_width=True)

    st.markdown("---")
    if sb() is None:
        st.warning("⚠️ Supabase not configured.\nTrade saving disabled.")
    if not llm_available():
        st.info("💡 Add LLM API key for AI research.\n(ANTHROPIC_API_KEY recommended)")

# ── Ticker loading ────────────────────────────────────────────────────────────
@st.cache_data(ttl=24 * 3600, show_spinner="Loading ticker universe...")
def load_tickers() -> pd.DataFrame:
    if TICKERS_PATH.exists():
        try:
            df = pd.read_csv(TICKERS_PATH)
            if len(df) >= 50:
                return df
        except Exception:
            pass
    df = build_universe_200()
    try:
        df.to_csv(TICKERS_PATH, index=False)
    except Exception:
        pass
    return df


tickers = load_tickers()
if tickers.empty:
    st.error("Failed to load ticker universe. Check internet connection.")
    st.stop()

# ── Signal computation ────────────────────────────────────────────────────────
@st.cache_data(ttl=4 * 3600, show_spinner="Computing signals (this takes ~60s first run)...")
def compute_universe_signals(_tickers_df: pd.DataFrame, cap: int, diversify: bool) -> pd.DataFrame:
    universe = _tickers_df.head(cap).copy()
    prices   = fetch_daily_history(universe["YahooSymbol"].tolist(), days=280)
    if prices.empty:
        return pd.DataFrame()

    sector_map = get_sector_map() if diversify else None
    scores     = compute_scores(prices, sector_map=sector_map, max_per_sector=3)
    if scores.empty:
        return pd.DataFrame()

    sym_map = dict(zip(_tickers_df["YahooSymbol"], _tickers_df["Symbol"]))
    scores["Symbol"] = scores["YahooSymbol"].map(sym_map).fillna(
        scores["YahooSymbol"].str.replace(".NS", "")
    )
    cols = ["Symbol", "YahooSymbol"] + [c for c in scores.columns if c not in ("Symbol", "YahooSymbol")]
    return scores[cols]


if refresh_btn:
    compute_universe_signals.clear()
    st.rerun()

with st.spinner("Loading signals..."):
    signals = compute_universe_signals(tickers, universe_cap, use_sectors)

# ── Helpers ───────────────────────────────────────────────────────────────────

def score_color(score: float) -> str:
    if score >= 70:
        return "🟢"
    elif score >= 50:
        return "🟡"
    elif score >= 30:
        return "🟠"
    return "🔴"


def make_price_chart(prices_df: pd.DataFrame, symbol: str, row: dict) -> go.Figure:
    """Candlestick chart with EMA overlays."""
    g = prices_df[prices_df["YahooSymbol"] == symbol].copy().tail(120)
    if g.empty:
        return go.Figure()

    close = g["close"].astype(float)
    fig   = go.Figure()

    # Candlestick
    fig.add_trace(go.Candlestick(
        x=g["date"], open=g["open"], high=g["high"],
        low=g["low"], close=g["close"],
        name="OHLC", increasing_line_color="#00D4AA", decreasing_line_color="#FF4B4B"
    ))

    # EMAs
    for span, color, name in [(10, "#FFD700", "EMA10"), (20, "#00BFFF", "EMA20"), (50, "#FF8C00", "EMA50")]:
        ema = close.ewm(span=span, adjust=False).mean()
        fig.add_trace(go.Scatter(x=g["date"], y=ema, mode="lines", name=name,
                                  line=dict(color=color, width=1.5)))

    # Support level
    if row.get("support"):
        fig.add_hline(y=row["support"], line_dash="dot", line_color="gray",
                      annotation_text=f"Support {row['support']}", annotation_position="right")

    fig.update_layout(
        title=f"{symbol} — Price Chart (Last 120 days)",
        xaxis_title="Date", yaxis_title="Price (₹)",
        height=450, template="plotly_dark",
        xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", y=1.02),
        margin=dict(l=0, r=0, t=40, b=0),
    )
    return fig


def make_snapshot_chart(snaps_df: pd.DataFrame) -> go.Figure:
    """Actual vs expected P&L chart over time."""
    if snaps_df.empty:
        return go.Figure()
    snaps_df = snaps_df.sort_values("snap_time")
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=snaps_df["snap_time"], y=snaps_df["pnl_pct"],
        name="Actual P&L %", line=dict(color="#00D4AA", width=2), mode="lines+markers"
    ))
    fig.add_trace(go.Scatter(
        x=snaps_df["snap_time"], y=snaps_df["expected_pnl_pct"],
        name="Expected P&L %", line=dict(color="#FFD700", width=2, dash="dash"), mode="lines"
    ))
    fig.add_hline(y=0, line_color="gray", line_dash="dot")
    fig.update_layout(
        title="Actual vs Expected P&L Over Time",
        height=320, template="plotly_dark",
        margin=dict(l=0, r=0, t=40, b=0),
    )
    return fig


# ── Keep a cached price reference for charts ──────────────────────────────────
@st.cache_data(ttl=4 * 3600, show_spinner=False)
def get_cached_prices(_tickers_df: pd.DataFrame, cap: int) -> pd.DataFrame:
    return fetch_daily_history(_tickers_df.head(cap)["YahooSymbol"].tolist(), days=180)


# ── TABS ──────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "🏆 Top Candidates",
    "🔎 Stock Detail",
    "🧾 My Trades",
    "⭐ Watchlist",
    "📈 Market Overview",
])

# ════════════════════════════════════════════════════════════════════════════════
# TAB 1: Top Candidates
# ════════════════════════════════════════════════════════════════════════════════
with tab1:
    st.subheader(f"🏆 Top {top_n} Win-Win Candidates (Rules-Based Watchlist)")
    st.info(
        "These are screened by trend + momentum + RSI + MACD + volume. "
        "Not financial advice. Always do your own research."
    )

    if signals is None or signals.empty:
        st.warning("⚠️ Signals not available. Check internet connection and try refreshing.")
    else:
        top = signals.head(top_n).copy()

        # Score badges
        top["⭐"] = top["score"].apply(lambda s: score_color(safe_float_val(s)))
        top["score"] = top["score"].apply(lambda s: f"{safe_float_val(s):.1f}")

        display_cols = ["⭐", "Symbol", "last_close", "score", "rsi", "r7_pct", "r30_pct",
                        "vol_ratio", "atr_pct", "w52_pct", "reasons"]
        available_cols = [c for c in display_cols if c in top.columns]

        st.dataframe(
            top[available_cols].rename(columns={
                "last_close": "Last ₹",
                "score":      "Score/100",
                "rsi":        "RSI",
                "r7_pct":     "7D %",
                "r30_pct":    "30D %",
                "vol_ratio":  "Vol Ratio",
                "atr_pct":    "ATR %",
                "w52_pct":    "52W%ile",
                "reasons":    "Signals",
            }),
            use_container_width=True,
            height=min(400, 60 + top_n * 38),
        )

        with st.expander("ℹ️ How the score works"):
            st.markdown("""
| Component | Points | Description |
|-----------|--------|-------------|
| Trend (EMA10 > EMA20 > EMA50) | +40 | Core trend alignment |
| Momentum (7D, 14D, 30D returns) | +30 | Price momentum |
| RSI 45–65 sweet spot | +8 | Not overbought/oversold |
| MACD histogram positive | +8 | Bullish momentum |
| Volume surge | +15 | Conviction buying |
| High volatility (ATR > 7%) | –15 | Risk penalty |
| Overbought RSI (>75) | –8 | Caution flag |
""")


def safe_float_val(val):
    try:
        f = float(val)
        return 0.0 if np.isnan(f) else f
    except Exception:
        return 0.0


# ════════════════════════════════════════════════════════════════════════════════
# TAB 2: Stock Detail
# ════════════════════════════════════════════════════════════════════════════════
with tab2:
    st.subheader("🔎 Stock Detail — Signals + News + AI Research")

    sym_list = tickers["Symbol"].sort_values().tolist()
    sel_sym  = st.selectbox("Select symbol", sym_list, key="detail_sym")
    sel_ysym = tickers.loc[tickers["Symbol"] == sel_sym, "YahooSymbol"].values[0]

    # Signal row
    sig_row = {}
    if signals is not None and not signals.empty:
        srow = signals[signals["Symbol"] == sel_sym]
        if not srow.empty:
            sig_row = srow.iloc[0].to_dict()

    col_l, col_r = st.columns([1, 1])

    with col_l:
        st.markdown("### 📊 Technical Signals")
        if sig_row:
            score_val = safe_float_val(sig_row.get("score", 0))
            st.markdown(f"**Overall Score: {score_color(score_val)} {score_val:.1f} / 100**")

            metrics = [
                ("RSI",      sig_row.get("rsi"),       ""),
                ("MACD",     sig_row.get("macd_hist"),  ""),
                ("7D %",     sig_row.get("r7_pct"),     "%"),
                ("30D %",    sig_row.get("r30_pct"),    "%"),
                ("ATR %",    sig_row.get("atr_pct"),    "%"),
                ("Vol Ratio",sig_row.get("vol_ratio"),  "x"),
                ("52W %ile", sig_row.get("w52_pct"),    "%"),
            ]
            c1, c2, c3 = st.columns(3)
            for i, (label, val, unit) in enumerate(metrics):
                target = [c1, c2, c3][i % 3]
                display = f"{safe_float_val(val):.2f}{unit}" if val is not None else "N/A"
                target.metric(label, display)

            st.markdown("**✅ Signals:**")
            for r in sig_row.get("reasons", "").split(" | "):
                if r.strip():
                    st.markdown(f"- {r.strip()}")

            st.markdown("**⚠️ Risks:**")
            for r in sig_row.get("risks", "").split(" | "):
                if r.strip():
                    st.markdown(f"- {r.strip()}")

            st.markdown("**🚫 Invalidation Triggers:**")
            for t in sig_row.get("invalidation", "").split(" | "):
                if t.strip():
                    st.markdown(f"- {t.strip()}")
        else:
            st.info("Symbol not in current signals universe. Try expanding universe size in sidebar.")

        # Quote info
        with st.expander("📋 Fundamentals (from Yahoo Finance)"):
            with st.spinner("Loading..."):
                info = fetch_quote_info(sel_ysym)
            if info:
                fi1, fi2 = st.columns(2)
                fi1.metric("Market Cap", f"₹{info.get('market_cap', 0)/1e7:.0f}Cr" if info.get("market_cap") else "N/A")
                fi2.metric("PE Ratio", f"{info.get('pe_ratio', 'N/A')}")
                fi1.metric("52W High", f"₹{info.get('52w_high', 'N/A')}")
                fi2.metric("52W Low",  f"₹{info.get('52w_low', 'N/A')}")
                fi1.metric("Beta", f"{info.get('beta', 'N/A')}")
                fi2.metric("Avg Volume", f"{info.get('avg_volume', 0)/1e5:.1f}L" if info.get("avg_volume") else "N/A")
                st.caption(f"Sector: {info.get('sector', 'N/A')} | Industry: {info.get('industry', 'N/A')}")
            else:
                st.caption("Fundamentals unavailable right now.")

    with col_r:
        st.markdown("### 📰 News & Sentiment")
        with st.spinner("Fetching news..."):
            news_df = fetch_news_for_symbol(sel_sym)
            flags   = risk_flags_from_headlines(news_df)
            sent_label, sent_score = sentiment_score(news_df)

        col_sent1, col_sent2 = st.columns(2)
        col_sent1.metric("News Sentiment", sent_label)
        col_sent2.metric("Sentiment Score", f"{sent_score:+.2f}")

        if flags:
            st.markdown("**Risk / Opportunity Flags:**")
            for f in flags:
                st.markdown(f"- {f}")
        else:
            st.success("✅ No significant risk flags detected in headlines.")

        if news_df is not None and not news_df.empty:
            st.markdown(f"**Latest Headlines** ({len(news_df)} found):")
            for _, row in news_df.head(15).iterrows():
                title = row.get("title", "")
                url   = row.get("url", "")
                pub   = row.get("published", "")
                src   = row.get("source", "")
                if title:
                    st.markdown(f"🔗 [{title}]({url}) — *{src}* {pub[:16] if pub else ''}")
        else:
            st.info("No news found. Try again later.")

    # ── Price chart ──────────────────────────────────────────────────────────
    st.markdown("---")
    with st.spinner("Loading price chart..."):
        chart_prices = get_cached_prices(tickers, universe_cap)
        sym_prices   = chart_prices[chart_prices["YahooSymbol"] == sel_ysym]

    if not sym_prices.empty:
        fig = make_price_chart(chart_prices, sel_ysym, sig_row)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Price chart unavailable for this symbol in current universe.")

    # ── LLM Research ─────────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 🧠 AI Research (Decision Support)")
    if not llm_available():
        st.info("Add `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `PERPLEXITY_API_KEY` to Streamlit Secrets to enable AI research.")
    else:
        if st.button("🧠 Generate AI Research Report", key="btn_llm"):
            with st.spinner("Generating research... (10–30s)"):
                headlines = []
                if news_df is not None and not news_df.empty:
                    headlines = news_df["title"].dropna().astype(str).tolist()
                text = research_summary(sel_sym, sig_row, flags, headlines)
            st.markdown(text)

    # ── Add to watchlist quick button ─────────────────────────────────────────
    if user and sb() is not None:
        if st.button(f"⭐ Add {sel_sym} to Watchlist", key="btn_add_wl_detail"):
            try:
                result = add_to_watchlist(user["id"], sel_sym, sel_ysym)
                if result is None:
                    st.info(f"{sel_sym} is already in your watchlist.")
                else:
                    st.success(f"✅ {sel_sym} added to watchlist!")
            except Exception as e:
                st.error(f"Error: {e}")


# ════════════════════════════════════════════════════════════════════════════════
# TAB 3: My Trades
# ════════════════════════════════════════════════════════════════════════════════
with tab3:
    st.subheader("🧾 My Trades — Track vs Expectation")

    if not user:
        st.warning("🔐 Login via the sidebar to save and track trades.")
        st.stop()
    if sb() is None:
        st.warning("⚠️ Supabase not configured. Cannot save trades.")
        st.stop()

    c_add, c_view = st.columns([1, 1.2])

    with c_add:
        st.markdown("#### ➕ Log a Trade")
        t_sym = st.selectbox("Symbol", tickers["Symbol"].sort_values().tolist(), key="trade_sym_sel")
        t_ysym = tickers.loc[tickers["Symbol"] == t_sym, "YahooSymbol"].values[0]

        t_date     = st.date_input("Buy date", value=date.today(), key="t_date")
        t_price    = st.number_input("Buy price (₹)", min_value=0.01, step=0.5, key="t_price")
        t_qty      = st.number_input("Qty / Units", min_value=0.01, step=1.0, key="t_qty")
        t_horizon  = st.selectbox("Horizon (days)", [3, 7, 14, 30, 60, 90, 180], index=3, key="t_horizon")
        t_exp_ret  = st.number_input("Expected return % (your target)", step=0.5, key="t_exp_ret")
        t_exp_exit = st.number_input("Target exit price ₹ (optional)", min_value=0.0, step=0.5, key="t_exp_exit")
        t_sl_price = st.number_input("Stop-loss price ₹", min_value=0.0, step=0.5, key="t_sl")
        t_thesis   = st.text_area("Why you entered (thesis)", key="t_thesis",
                                   placeholder="e.g. EMA20 crossed above EMA50, volume surge...")
        t_invalid  = st.text_area("Your invalidation rule", key="t_invalid",
                                   placeholder="e.g. Close below EMA50 or drop >8% from entry")

        if st.button("✅ Save Trade", key="btn_save_trade", use_container_width=True):
            if t_price <= 0 or t_qty <= 0:
                st.error("Enter valid price and quantity.")
            else:
                try:
                    insert_trade(user["id"], {
                        "symbol":             t_sym,
                        "yahoo_symbol":       t_ysym,
                        "buy_date":           str(t_date),
                        "buy_price":          float(t_price),
                        "qty":                float(t_qty),
                        "horizon_days":       int(t_horizon),
                        "expected_return_pct": float(t_exp_ret),
                        "expected_exit_price": float(t_exp_exit) if t_exp_exit > 0 else None,
                        "thesis":             t_thesis,
                        "invalidation_rules": t_invalid,
                    })
                    st.success(f"✅ Trade in {t_sym} saved!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Save failed: {e}")

    with c_view:
        st.markdown("#### 📋 Your Open Trades")
        try:
            res    = list_trades(user["id"])
            trades = pd.DataFrame(res.data or [])
        except Exception as e:
            st.error(f"Could not load trades: {e}")
            trades = pd.DataFrame()

        if trades.empty:
            st.info("No trades yet. Log your first trade on the left.")
        else:
            # Filter to OPEN
            open_trades = trades[trades.get("status", pd.Series(["OPEN"] * len(trades))) == "OPEN"]
            st.caption(f"{len(open_trades)} open trade(s)")

            display_t = trades[["id", "symbol", "buy_date", "buy_price", "qty",
                                  "horizon_days", "expected_return_pct", "status"]].copy()
            st.dataframe(display_t, use_container_width=True, height=200)

            st.markdown("#### 📸 Daily Snapshot")
            trade_options = trades[["id", "symbol"]].apply(
                lambda r: f"#{r['id']} — {r['symbol']}", axis=1
            ).tolist()
            selected_label = st.selectbox("Select trade", trade_options, key="snap_sel")
            if selected_label:
                trade_id = int(selected_label.split("—")[0].replace("#", "").strip())
                trow = trades[trades["id"] == trade_id].iloc[0]

                with st.spinner("Fetching latest close..."):
                    last_close = fetch_last_close(trow["yahoo_symbol"])

                if last_close is None:
                    st.warning("⚠️ Could not fetch price. Market may be closed or symbol unavailable.")
                else:
                    buy    = float(trow["buy_price"])
                    qty_   = float(trow["qty"])
                    pnl_p  = ((last_close / buy) - 1) * 100
                    pnl_v  = (last_close - buy) * qty_
                    exp_p  = float(trow.get("expected_return_pct") or 0)
                    exp_v  = (buy * exp_p / 100) * qty_

                    m1, m2, m3, m4 = st.columns(4)
                    m1.metric("Last Close", f"₹{last_close:.2f}")
                    m2.metric("Actual P&L %", f"{pnl_p:+.2f}%",
                               delta=f"{pnl_p - exp_p:+.1f}% vs target")
                    m3.metric("Actual P&L ₹", f"₹{pnl_v:+.2f}")
                    m4.metric("Target P&L ₹", f"₹{exp_v:+.2f}")

                    # Check invalidation
                    inv_rule = str(trow.get("invalidation_rules", ""))
                    if inv_rule:
                        st.info(f"📌 Your invalidation rule: _{inv_rule}_")

                    col_snap, col_close = st.columns(2)
                    with col_snap:
                        if st.button("📌 Save Snapshot", key="btn_snap"):
                            try:
                                add_snapshot({
                                    "trade_id":          int(trade_id),
                                    "last_close":        float(last_close),
                                    "pnl_pct":           float(pnl_p),
                                    "pnl_value":         float(pnl_v),
                                    "expected_pnl_pct":  float(exp_p),
                                    "expected_pnl_value": float(exp_v),
                                })
                                st.success("✅ Snapshot saved!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Snapshot failed: {e}")

                    with col_close:
                        if st.button("✅ Mark CLOSED", key="btn_close_trade"):
                            try:
                                update_trade_status(int(trade_id), "CLOSED")
                                st.success("Trade marked closed.")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Update failed: {e}")

                    # Snapshot history + chart
                    try:
                        snaps = list_snapshots(int(trade_id))
                        snaps_df = pd.DataFrame(snaps.data or [])
                    except Exception:
                        snaps_df = pd.DataFrame()

                    if not snaps_df.empty:
                        st.markdown("##### 📈 P&L History")
                        st.plotly_chart(make_snapshot_chart(snaps_df), use_container_width=True)
                        with st.expander("Raw snapshot data"):
                            st.dataframe(snaps_df[["snap_time", "last_close", "pnl_pct",
                                                    "pnl_value", "expected_pnl_pct", "expected_pnl_value"]],
                                         use_container_width=True)


# ════════════════════════════════════════════════════════════════════════════════
# TAB 4: Watchlist
# ════════════════════════════════════════════════════════════════════════════════
with tab4:
    st.subheader("⭐ My Watchlist")

    if not user:
        st.warning("🔐 Login via the sidebar to use the watchlist.")
    elif sb() is None:
        st.warning("⚠️ Supabase not configured.")
    else:
        # Add from top candidates
        if signals is not None and not signals.empty:
            wl_pick  = st.selectbox("Add from top candidates", signals["Symbol"].head(50).tolist(), key="wl_pick")
            wl_ysym  = tickers.loc[tickers["Symbol"] == wl_pick, "YahooSymbol"].values[0]
            if st.button("➕ Add to Watchlist", key="btn_wl_add"):
                try:
                    result = add_to_watchlist(user["id"], wl_pick, wl_ysym)
                    if result is None:
                        st.info(f"{wl_pick} already in watchlist.")
                    else:
                        st.success(f"✅ {wl_pick} added!")
                        st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")
        else:
            st.info("Signals not loaded. Refresh to add from candidates.")

        st.markdown("---")
        try:
            wl_res = list_watchlist(user["id"])
            wdf    = pd.DataFrame(wl_res.data or [])
        except Exception as e:
            st.error(f"Could not load watchlist: {e}")
            wdf = pd.DataFrame()

        if wdf.empty:
            st.info("Your watchlist is empty. Add symbols above or from Stock Detail tab.")
        else:
            st.markdown(f"**{len(wdf)} symbol(s) on watchlist:**")

            # Enrich with live signals
            if signals is not None and not signals.empty:
                wdf = wdf.merge(
                    signals[["Symbol", "last_close", "score", "rsi", "r7_pct", "reasons", "risks"]],
                    left_on="symbol", right_on="Symbol", how="left"
                ).drop(columns=["Symbol"], errors="ignore")

            st.dataframe(wdf, use_container_width=True)

            rem_sym = st.selectbox("Remove symbol", wdf["symbol"].tolist(), key="wl_rem")
            if st.button("🗑️ Remove from Watchlist", key="btn_wl_rem"):
                try:
                    remove_watchlist_item(user["id"], rem_sym)
                    st.success(f"✅ {rem_sym} removed.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")


# ════════════════════════════════════════════════════════════════════════════════
# TAB 5: Market Overview
# ════════════════════════════════════════════════════════════════════════════════
with tab5:
    st.subheader("📈 Market Overview — Nifty 200 Universe")

    if signals is None or signals.empty:
        st.warning("Signals not loaded. Click Refresh in the sidebar.")
    else:
        # Score distribution
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Score Distribution")
            fig_hist = px.histogram(
                signals, x="score", nbins=20,
                title="Score Distribution (all stocks)",
                color_discrete_sequence=["#00D4AA"],
                template="plotly_dark"
            )
            st.plotly_chart(fig_hist, use_container_width=True)

        with c2:
            st.markdown("#### RSI Distribution")
            fig_rsi = px.histogram(
                signals, x="rsi", nbins=20,
                title="RSI Distribution",
                color_discrete_sequence=["#FFD700"],
                template="plotly_dark"
            )
            fig_rsi.add_vline(x=30, line_dash="dash", line_color="red",   annotation_text="Oversold")
            fig_rsi.add_vline(x=70, line_dash="dash", line_color="orange",annotation_text="Overbought")
            st.plotly_chart(fig_rsi, use_container_width=True)

        # Trend breakdown
        st.markdown("#### Trend Breakdown")
        col_t1, col_t2, col_t3, col_t4 = st.columns(4)
        total   = len(signals)
        in_short = signals["trend_short"].sum() if "trend_short" in signals.columns else 0
        in_med   = signals["trend_medium"].sum() if "trend_medium" in signals.columns else 0
        in_long  = signals["trend_long"].sum()  if "trend_long" in signals.columns  else 0

        col_t1.metric("Total stocks", total)
        col_t2.metric("Short uptrend", f"{int(in_short)} ({in_short/total*100:.0f}%)")
        col_t3.metric("Medium uptrend", f"{int(in_med)} ({in_med/total*100:.0f}%)")
        col_t4.metric("Long uptrend", f"{int(in_long)} ({in_long/total*100:.0f}%)")

        # Scatter: score vs r30
        st.markdown("#### Score vs 30D Return (Bubble = Volume Ratio)")
        scatter_df = signals.dropna(subset=["score", "r30_pct", "vol_ratio"]).copy()
        if not scatter_df.empty:
            fig_sc = px.scatter(
                scatter_df, x="r30_pct", y="score",
                size="vol_ratio", color="rsi",
                hover_name="Symbol",
                hover_data=["last_close", "atr_pct"],
                labels={"r30_pct": "30D Return %", "score": "Score", "rsi": "RSI"},
                color_continuous_scale="RdYlGn",
                range_color=[30, 70],
                template="plotly_dark",
                title="Score vs 30D Return (size = volume ratio, color = RSI)",
            )
            st.plotly_chart(fig_sc, use_container_width=True)

        # Top movers
        st.markdown("#### Top 5 Movers (7D)")
        if "r7_pct" in signals.columns:
            top5up   = signals.nlargest(5,  "r7_pct")[["Symbol", "r7_pct", "score", "rsi"]]
            top5down = signals.nsmallest(5, "r7_pct")[["Symbol", "r7_pct", "score", "rsi"]]
            mv1, mv2 = st.columns(2)
            mv1.markdown("**🟢 Top Gainers**")
            mv1.dataframe(top5up,  use_container_width=True)
            mv2.markdown("**🔴 Top Losers**")
            mv2.dataframe(top5down, use_container_width=True)

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.caption(
    "⚠️ Stock Scout Cloud is a **decision-support tool only**. "
    "It does not constitute financial, investment, or trading advice. "
    "Past signals do not guarantee future performance. "
    "Always consult a SEBI-registered financial advisor before making investment decisions."
)
