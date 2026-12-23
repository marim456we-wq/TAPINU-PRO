import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from streamlit_autorefresh import st_autorefresh

# ---------------------------------------------------------
# TAPINU PRO - Educational Stock Market Dashboard
# ---------------------------------------------------------
st.set_page_config(
    page_title="TAPINU PRO | Stock Market Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Refresh the dashboard every 15 seconds. This refreshes the page,
# but does not guarantee exchange-level real-time quotes.
st_autorefresh(interval=15_000, key="tapinu_refresh")

st.markdown("""
<style>
    .stApp { background: #080d18; color: #e8eefc; }
    [data-testid="stSidebar"] { background: #101827; }
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    .hero {
        padding: 22px 24px; border: 1px solid #26364f; border-radius: 16px;
        background: linear-gradient(120deg,#101d32,#111827 60%,#17233b);
        margin-bottom: 18px;
    }
    .hero h1 { margin: 0; color: #f4f7ff; font-size: 2rem; }
    .hero p { color: #9fb0ca; margin: 7px 0 0 0; }
    div[data-testid="stMetric"] {
        background: #111c2e; border: 1px solid #26364f;
        padding: 13px; border-radius: 12px;
    }
    .small-note { color: #91a2bd; font-size: .85rem; }
    .signal {
        padding: 12px 15px; border-radius: 10px; font-weight: 700;
        border: 1px solid #34445f; background: #111c2e;
    }
</style>
""", unsafe_allow_html=True)

# Current Yahoo Finance symbols after the Tata Motors demerger.
INDIA_STOCKS = {
    "Reliance Industries": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "Infosys": "INFY.NS",
    "HDFC Bank": "HDFCBANK.NS",
    "ICICI Bank": "ICICIBANK.NS",
    "State Bank of India": "SBIN.NS",
    "Wipro": "WIPRO.NS",
    "ITC": "ITC.NS",
    "Larsen & Toubro": "LT.NS",
    "Bharti Airtel": "BHARTIARTL.NS",
    "Adani Enterprises": "ADANIENT.NS",
    "Tata Motors Passenger Vehicles": "TMPV.NS",
    "Tata Motors Commercial Vehicles": "TMCV.NS",
    "Tata Steel": "TATASTEEL.NS",
    "Maruti Suzuki": "MARUTI.NS",
    "Mahindra & Mahindra": "M&M.NS",
    "Hindustan Unilever": "HINDUNILVR.NS",
    "Bajaj Finance": "BAJFINANCE.NS",
    "Axis Bank": "AXISBANK.NS",
    "Kotak Mahindra Bank": "KOTAKBANK.NS",
}
USA_STOCKS = {
    "Apple": "AAPL",
    "Microsoft": "MSFT",
    "NVIDIA": "NVDA",
    "Tesla": "TSLA",
    "Amazon": "AMZN",
    "Alphabet (Google)": "GOOGL",
    "Meta Platforms": "META",
    "Netflix": "NFLX",
    "AMD": "AMD",
    "Intel": "INTC",
    "Coca-Cola": "KO",
    "Walmart": "WMT",
}

@st.cache_data(ttl=45, show_spinner=False)
def get_history(symbol: str, period: str, interval: str) -> pd.DataFrame:
    ticker = yf.Ticker(symbol)
    df = ticker.history(period=period, interval=interval, auto_adjust=False, actions=False)
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.copy()
    df.index = pd.to_datetime(df.index)
    if df.index.tz is not None:
        df.index = df.index.tz_localize(None)
    return df.dropna(subset=["Open", "High", "Low", "Close"])

@st.cache_data(ttl=45, show_spinner=False)
def get_quote(symbol: str):
    try:
        fast = yf.Ticker(symbol).fast_info
        price = fast.get("last_price", None)
        previous = fast.get("previous_close", None)
        currency = fast.get("currency", None)
        return price, previous, currency
    except Exception:
        return None, None, None

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    data = df.copy()
    close = data["Close"]
    data["SMA20"] = close.rolling(20).mean()
    data["SMA50"] = close.rolling(50).mean()
    data["EMA20"] = close.ewm(span=20, adjust=False).mean()
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    data["RSI14"] = 100 - (100 / (1 + rs))
    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    data["MACD"] = ema12 - ema26
    data["MACD_SIGNAL"] = data["MACD"].ewm(span=9, adjust=False).mean()
    return data

def technical_bias(df: pd.DataFrame):
    if len(df) < 55:
        return "NEUTRAL", "Not enough historical candles for a stable indicator reading."
    last = df.iloc[-1]
    score = 0
    if pd.notna(last["EMA20"]) and last["Close"] > last["EMA20"]:
        score += 1
    if pd.notna(last["SMA50"]) and last["Close"] > last["SMA50"]:
        score += 1
    if pd.notna(last["RSI14"]):
        if 50 < last["RSI14"] < 70:
            score += 1
        elif last["RSI14"] < 40:
            score -= 1
    if pd.notna(last["MACD"]) and pd.notna(last["MACD_SIGNAL"]):
        score += 1 if last["MACD"] > last["MACD_SIGNAL"] else -1
    if score >= 2:
        return "BUY BIAS", "Several technical indicators currently lean positive."
    if score <= -1:
        return "SELL BIAS", "Several technical indicators currently lean negative."
    return "NEUTRAL", "Technical indicators are mixed or inconclusive."

def money(value, currency):
    if value is None or pd.isna(value):
        return "N/A"
    symbol = "₹" if currency == "INR" else "$" if currency == "USD" else (currency or "")
    return f"{symbol}{value:,.2f}"

def market_status(market):
    now = datetime.now(ZoneInfo("Asia/Kolkata" if market == "India" else "America/New_York"))
    if now.weekday() >= 5:
        return "Scheduled market closed"
    start, end = ((9, 15), (15, 30)) if market == "India" else ((9, 30), (16, 0))
    current = now.hour * 60 + now.minute
    if start[0] * 60 + start[1] <= current < end[0] * 60 + end[1]:
        return "Within scheduled market hours"
    return "Outside scheduled market hours"

st.markdown("""
<div class="hero">
  <h1>📈 TAPINU PRO</h1>
  <p>AI-assisted stock market monitoring · Global markets · Educational dashboard</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.header("⚙️ Dashboard Settings")
    market = st.selectbox("Quick-pick market", ["India", "USA", "Global search"])
    stock_map = INDIA_STOCKS if market == "India" else USA_STOCKS if market == "USA" else {}
    if stock_map:
        selected_name = st.selectbox("Quick-pick stock", list(stock_map.keys()))
        symbol = stock_map[selected_name]
        st.caption("Use Global search to find companies listed on other exchanges.")
    else:
        selected_name = "Global stock search"
        symbol = ""
    search_text = st.text_input(
        "🌍 Search any company or ticker worldwide",
        placeholder="Examples: Toyota, Samsung, Tata Motors, AAPL, 7203.T, 005930.KS"
    )
    if search_text.strip():
        try:
            search_results = yf.Search(search_text.strip(), max_results=12, news_count=0).quotes
        except Exception:
            search_results = []
        if search_results:
            choices = {}
            for item in search_results:
                ticker_symbol = item.get("symbol")
                if ticker_symbol:
                    label = f"{item.get('shortname') or item.get('longname') or ticker_symbol} ({ticker_symbol})"
                    choices[label] = ticker_symbol
            if choices:
                chosen_label = st.selectbox("Choose matching global listing", list(choices.keys()))
                symbol = choices[chosen_label]
                selected_name = chosen_label
            else:
                st.warning("No matching ticker found. Try the exact exchange ticker.")
        else:
            st.warning("No search results. Try a ticker symbol or a different company spelling.")
    if not symbol:
        st.info("Choose a quick-pick market and stock, or search for a company above.")
        st.stop()
    period_label = st.selectbox("Chart History", ["1 Day (Intraday)", "5 Days", "1 Month", "3 Months", "6 Months", "1 Year", "2 Years"], index=0)
    period_interval = {
        "1 Day (Intraday)": ("1d", "1m"),
        "5 Days": ("5d", "5m"),
        "1 Month": ("1mo", "1d"),
        "3 Months": ("3mo", "1d"),
        "6 Months": ("6mo", "1d"),
        "1 Year": ("1y", "1d"),
        "2 Years": ("2y", "1d"),
    }
    period, interval = period_interval[period_label]
    st.caption("Auto-refresh: every 15 seconds · Default chart: 1-minute candles")
    st.caption("Data source: Yahoo Finance search and market data (coverage and delays vary by exchange).")

currency = "INR" if market == "India" else "USD"
st.subheader(f"{selected_name}  ·  `{symbol}`")
st.caption(f"{market} market | {market_status(market)} | Last checked: {datetime.now().strftime('%d %b %Y, %I:%M:%S %p')}")

with st.spinner("Loading market data..."):
    history = get_history(symbol, period, interval)
    quote, previous_close, quote_currency = get_quote(symbol)

if history.empty:
    st.error(f"Could not load market data for `{symbol}`.")
    st.warning(
        "Yahoo Finance did not return historical data for this ticker. "
        "Check the ticker spelling, try again later, or select another symbol. "
        "For Tata Motors India, search TMPV.NS (Passenger Vehicles) or TMCV.NS (Commercial Vehicles), "
        "not the old TATAMOTORS.NS symbol."
    )
    st.info("Try a global company name or exchange ticker in the sidebar search. Tata Motors India: TMPV.NS or TMCV.NS.")
    st.stop()

history = add_indicators(history)
last = history.iloc[-1]
close = float(last["Close"])
previous = float(history.iloc[-2]["Close"]) if len(history) > 1 else previous_close
change = close - previous if previous is not None and not pd.isna(previous) else 0
change_pct = (change / previous * 100) if previous and not pd.isna(previous) and previous != 0 else 0
bias, bias_reason = technical_bias(history)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Latest available close", money(close, currency), f"{change:+.2f} ({change_pct:+.2f}%)")
c2.metric("Day High", money(float(last["High"]), currency))
c3.metric("Day Low", money(float(last["Low"]), currency))
c4.metric("Volume", f"{int(last['Volume']):,}" if pd.notna(last["Volume"]) else "N/A")

st.markdown("---")
left, right = st.columns([2.25, 1])
with left:
    st.subheader("🕯️ Moving Intraday Candlestick Chart")\n    st.caption("Chart refreshes every 15 seconds when fresh market data is available. Candles move only when the data provider publishes new prices; outside market hours or during delayed data, the chart may stay still.")
    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=history.index,
        open=history["Open"], high=history["High"],
        low=history["Low"], close=history["Close"],
        name="Price",
        increasing_line_color="#19c784",
        decreasing_line_color="#ff5364",
    ))
    fig.add_trace(go.Scatter(x=history.index, y=history["EMA20"], mode="lines",
                             name="EMA 20", line=dict(width=1.5, color="#f5b942")))
    fig.update_layout(
        template="plotly_dark", height=570, margin=dict(l=10, r=10, t=35, b=10),
        paper_bgcolor="#080d18", plot_bgcolor="#080d18",
        xaxis_rangeslider_visible=False, uirevision=symbol + period_label, legend=dict(orientation="h", y=1.02, x=0),
        xaxis_title="Date / Time", yaxis_title=f"Price ({currency})",
    )
    fig.update_xaxes(showgrid=True, gridcolor="#1c2a40")
    fig.update_yaxes(showgrid=True, gridcolor="#1c2a40")
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("🧠 TAPINU Analysis")
    if bias == "BUY BIAS":
        st.success(bias)
    elif bias == "SELL BIAS":
        st.error(bias)
    else:
        st.info(bias)
    st.write(bias_reason)
    st.markdown("**Technical indicators**")
    st.metric("RSI (14)", f"{last['RSI14']:.2f}" if pd.notna(last["RSI14"]) else "N/A")
    st.metric("SMA (20)", money(last["SMA20"], currency))
    st.metric("SMA (50)", money(last["SMA50"], currency))
    st.metric("EMA (20)", money(last["EMA20"], currency))
    st.metric("MACD", f"{last['MACD']:.4f}" if pd.notna(last["MACD"]) else "N/A")
    st.caption("This is rule-based technical analysis, not a guaranteed prediction or a machine-learning probability.")

tab1, tab2, tab3, tab4 = st.tabs(["📊 Market Watch", "📘 Historical Data", "💼 Virtual Portfolio", "ℹ️ About"])

with tab1:
    st.subheader(f"{market} Market Watch")
    watch_rows = []
    for name, ticker in list(stock_map.items()):
        try:
            h = get_history(ticker, "5d", "1d")
            if not h.empty:
                p = float(h["Close"].iloc[-1])
                prev = float(h["Close"].iloc[-2]) if len(h) > 1 else p
                pct = ((p - prev) / prev * 100) if prev else 0
                watch_rows.append({"Company": name, "Ticker": ticker, "Latest close": p, "Change %": pct})
        except Exception:
            continue
    if watch_rows:
        watch_df = pd.DataFrame(watch_rows)
        st.dataframe(watch_df, use_container_width=True, hide_index=True,
                     column_config={"Latest close": st.column_config.NumberColumn(format="%.2f"),
                                    "Change %": st.column_config.NumberColumn(format="%.2f%%")})
    else:
        st.info("Market watch data is temporarily unavailable.")

with tab2:
    st.subheader("Historical OHLC Data")
    show = history[["Open", "High", "Low", "Close", "Volume"]].tail(100).sort_index(ascending=False)
    st.dataframe(show, use_container_width=True)
    st.download_button("Download CSV", show.to_csv().encode("utf-8"),
                       file_name=f"{symbol.replace('.', '_')}_history.csv", mime="text/csv")

with tab3:
    st.subheader("Virtual Portfolio (Educational only)")
    st.caption("Paper tracking only. No broker connection and no real orders are placed.")
    if "virtual_holdings" not in st.session_state:
        st.session_state.virtual_holdings = []
    with st.form("add_virtual_holding"):
        p1, p2, p3 = st.columns(3)
        holding_symbol = p1.text_input("Ticker", value=symbol)
        holding_qty = p2.number_input("Quantity", min_value=1, value=1, step=1)
        holding_price = p3.number_input("Buy price", min_value=0.0, value=float(close), step=1.0)
        submitted = st.form_submit_button("Add virtual holding")
    if submitted:
        st.session_state.virtual_holdings.append({
            "Ticker": holding_symbol.upper(), "Quantity": int(holding_qty),
            "Buy price": float(holding_price), "Market": market
        })
        st.success("Added to virtual portfolio.")
    if st.session_state.virtual_holdings:
        st.dataframe(pd.DataFrame(st.session_state.virtual_holdings), use_container_width=True, hide_index=True)
        if st.button("Clear virtual portfolio"):
            st.session_state.virtual_holdings = []
            st.rerun()
    else:
        st.info("No virtual holdings added yet.")

with tab4:
    st.subheader("About TAPINU PRO")
    st.markdown("""
- Read-only educational stock dashboard with worldwide Yahoo Finance symbol search and India/USA quick picks.
- Candlestick chart with EMA 20, SMA 20, SMA 50, RSI 14 and MACD.
- Technical bias is an indicator summary, not a guaranteed BUY/SELL instruction.
- No broker connection, no real-money trading and no order execution.
- Yahoo Finance data can be delayed, rate-limited, incomplete or unavailable.
- A 15-second page refresh does **not** mean the underlying quote updates every second.
- Market-hours label is approximate and does not account for every exchange holiday.
""")

st.markdown("---")
st.markdown(
    '<p class="small-note">Disclaimer: For education and research only. '
    'Not investment advice. Verify prices and company information independently.</p>',
    unsafe_allow_html=True
)
