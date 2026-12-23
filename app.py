
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from streamlit_autorefresh import st_autorefresh

# =====================================================
# PAGE SETTINGS
# =====================================================

st.set_page_config(
    page_title="STOCK MARKET PRICE PREDICTION",
    page_icon="📈",
    layout="wide"
)

st_autorefresh(interval=15000, key="stock_refresh")

# =====================================================
# DESIGN
# =====================================================

st.markdown("""
<style>
.stApp {
    background-color: #080d18;
    color: white;
}
[data-testid="stSidebar"] {
    background-color: #101827;
}
h1, h2, h3 {
    color: #00ff88;
}
div[data-testid="stMetric"] {
    background: #111c2e;
    padding: 15px;
    border-radius: 10px;
    border: 1px solid #26364d;
}
</style>
""", unsafe_allow_html=True)

# =====================================================
# HEADER
# =====================================================

st.title("📈 STOCK MARKET PRICE PREDICTION")
st.caption(
    "GLOBAL STOCK MARKET DASHBOARD | INDIA & USA | "
    "AUTO REFRESH EVERY 15 SECONDS"
)

st.divider()

# =====================================================
# STOCK LIST
# =====================================================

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
    "Tata Motors Passenger Vehicles": "TMPV.NS",
    "Tata Motors Commercial Vehicles": "TMCV.NS",
    "Tata Steel": "TATASTEEL.NS",
    "Adani Enterprises": "ADANIENT.NS",
    "Eternal": "ETERNAL.NS",
    "Axis Bank": "AXISBANK.NS",
    "Maruti Suzuki": "MARUTI.NS",
    "Bajaj Finance": "BAJFINANCE.NS"
}

USA_STOCKS = {
    "Apple": "AAPL",
    "Microsoft": "MSFT",
    "NVIDIA": "NVDA",
    "Amazon": "AMZN",
    "Tesla": "TSLA",
    "Google": "GOOGL",
    "Meta": "META",
    "Netflix": "NFLX",
    "Intel": "INTC",
    "AMD": "AMD",
    "Walmart": "WMT",
    "Coca-Cola": "KO",
    "PayPal": "PYPL",
    "Adobe": "ADBE"
}

# =====================================================
# STOCK SEARCH
# =====================================================

@st.cache_data(ttl=10)
def search_stocks(query):
    try:
        result = yf.Search(
            query,
            max_results=20,
            news_count=0
        )

        stocks = {}

        for item in result.quotes:
            symbol = item.get("symbol")
            name = (
                item.get("longname")
                or item.get("shortname")
                or symbol
            )

            if symbol:
                stocks[f"{name} ({symbol})"] = symbol

        return stocks

    except Exception:
        return {}


# =====================================================
# GET STOCK DATA
# =====================================================

@st.cache_data(ttl=10)
def get_stock_data(symbol, period, interval):
    try:
        data = yf.Ticker(symbol).history(
            period=period,
            interval=interval,
            auto_adjust=True
        )

        if data.empty:
            return pd.DataFrame()

        return data.dropna(subset=["Close"])

    except Exception:
        return pd.DataFrame()


# =====================================================
# TECHNICAL INDICATORS
# =====================================================

def calculate_indicators(data):

    data = data.copy()

    data["SMA20"] = data["Close"].rolling(20).mean()
    data["SMA50"] = data["Close"].rolling(50).mean()

    data["EMA20"] = data["Close"].ewm(
        span=20,
        adjust=False
    ).mean()

    delta = data["Close"].diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    data["RSI"] = 100 - (100 / (1 + rs))

    data["RSI"] = data["RSI"].fillna(50)

    ema12 = data["Close"].ewm(
        span=12,
        adjust=False
    ).mean()

    ema26 = data["Close"].ewm(
        span=26,
        adjust=False
    ).mean()

    data["MACD"] = ema12 - ema26

    data["MACD_SIGNAL"] = data["MACD"].ewm(
        span=9,
        adjust=False
    ).mean()

    return data


# =====================================================
# BUY HOLD SELL SIGNAL
# =====================================================

def get_trading_signal(data):

    latest = data.iloc[-1]

    score = 0

    if latest["Close"] > latest["EMA20"]:
        score += 1
    else:
        score -= 1

    if latest["Close"] > latest["SMA20"]:
        score += 1
    else:
        score -= 1

    if latest["MACD"] > latest["MACD_SIGNAL"]:
        score += 1
    else:
        score -= 1

    if 50 < latest["RSI"] < 70:
        score += 1

    elif latest["RSI"] < 30:
        score += 1

    elif latest["RSI"] > 70:
        score -= 1

    elif latest["RSI"] < 50:
        score -= 1

    if score >= 2:
        signal = "BUY"
        reason = "Positive technical trend"
        color = "green"

    elif score <= -2:
        signal = "SELL"
        reason = "Negative technical trend"
        color = "red"

    else:
        signal = "HOLD"
        reason = "Mixed indicators - wait and watch"
        color = "orange"

    return signal, score, reason, color


# =====================================================
# RISK MANAGEMENT CALCULATION
# =====================================================

def calculate_risk(data, signal):

    latest = data.iloc[-1]
    entry = float(latest["Close"])

    high_low = data["High"] - data["Low"]
    high_close = abs(data["High"] - data["Close"].shift())
    low_close = abs(data["Low"] - data["Close"].shift())

    true_range = pd.concat(
        [high_low, high_close, low_close],
        axis=1
    ).max(axis=1)

    atr = true_range.rolling(14).mean().iloc[-1]

    if pd.isna(atr) or atr <= 0:
        atr = entry * 0.02

    if signal == "BUY":
        stop_loss = entry - (1.5 * atr)
        target = entry + (3 * atr)

    elif signal == "SELL":
        stop_loss = entry + (1.5 * atr)
        target = entry - (3 * atr)

    else:
        stop_loss = entry - (1.5 * atr)
        target = entry + (3 * atr)

    risk = abs(entry - stop_loss)
    reward = abs(target - entry)

    ratio = reward / risk if risk else 0

    return entry, stop_loss, target, ratio


# =====================================================
# SIDEBAR
# =====================================================

st.sidebar.title("⚙️ Dashboard Settings")

market = st.sidebar.selectbox(
    "Select Market",
    ["Global Search", "India", "USA"]
)

symbol = None
stock_name = None

if market == "India":

    stock_name = st.sidebar.selectbox(
        "Select Indian Stock",
        list(INDIA_STOCKS.keys())
    )

    symbol = INDIA_STOCKS[stock_name]

elif market == "USA":

    stock_name = st.sidebar.selectbox(
        "Select USA Stock",
        list(USA_STOCKS.keys())
    )

    symbol = USA_STOCKS[stock_name]

else:

    query = st.sidebar.text_input(
        "Search Global Stock",
        placeholder="Apple, Tesla, TCS..."
    )

    if query:

        results = search_stocks(query)

        if results:

            selected = st.sidebar.selectbox(
                "Select Search Result",
                list(results.keys())
            )

            symbol = results[selected]
            stock_name = selected

        else:
            st.sidebar.warning("No stock found.")

# =====================================================
# CHART PERIOD
# =====================================================

st.sidebar.divider()

period_option = st.sidebar.selectbox(
    "Select Chart Period",
    [
        "1 Day",
        "5 Days",
        "1 Month",
        "3 Months",
        "6 Months",
        "1 Year",
        "2 Years",
        "5 Years"
    ]
)

period_settings = {
    "1 Day": ("1d", "1m"),
    "5 Days": ("5d", "5m"),
    "1 Month": ("1mo", "1d"),
    "3 Months": ("3mo", "1d"),
    "6 Months": ("6mo", "1d"),
    "1 Year": ("1y", "1d"),
    "2 Years": ("2y", "1d"),
    "5 Years": ("5y", "1wk")
}

period, interval = period_settings[period_option]

show_indicators = st.sidebar.checkbox(
    "Show Indicators",
    value=True
)

st.sidebar.caption("Data: Yahoo Finance")
st.sidebar.caption("No broker / No real orders")

# =====================================================
# MAIN DASHBOARD
# =====================================================

if symbol:

    st.subheader(f"📊 {stock_name}")
    st.caption(f"Symbol: {symbol}")

    with st.spinner("Loading stock data..."):

        data = get_stock_data(
            symbol,
            period,
            interval
        )

    if data.empty:

        st.error(
            "Stock data unavailable. Check the symbol or try again later."
        )
        st.stop()

    data = calculate_indicators(data)

    latest = data.iloc[-1]

    current_price = float(latest["Close"])

    previous_price = (
        float(data.iloc[-2]["Close"])
        if len(data) > 1
        else current_price
    )

    change = current_price - previous_price

    change_percent = (
        change / previous_price * 100
        if previous_price != 0
        else 0
    )

    # =================================================
    # PRICE METRICS
    # =================================================

    st.subheader("💰 Market Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Latest Price",
        f"{current_price:,.2f}",
        f"{change_percent:.2f}%"
    )

    col2.metric(
        "High",
        f"{data['High'].iloc[-1]:,.2f}"
    )

    col3.metric(
        "Low",
        f"{data['Low'].iloc[-1]:,.2f}"
    )

    col4.metric(
        "Volume",
        f"{int(data['Volume'].iloc[-1]):,}"
    )

    st.divider()

    # =================================================
    # LIVE LINE CHART
    # =================================================

    st.subheader("📈 Stock Price Chart")

    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=data.index,
            y=data["Close"],
            mode="lines",
            name="Stock Price",
            line=dict(
                color="#00ff66",
                width=3
            ),
            fill="tozeroy",
            fillcolor="rgba(0,255,102,0.08)"
        )
    )

    if show_indicators:

        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=data["SMA20"],
                mode="lines",
                name="SMA 20",
                line=dict(color="#ffaa00", width=1.5)
            )
        )

        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=data["EMA20"],
                mode="lines",
                name="EMA 20",
                line=dict(color="#00ccff", width=1.5)
            )
        )

        fig.add_trace(
            go.Scatter(
                x=data.index,
                y=data["SMA50"],
                mode="lines",
                name="SMA 50",
                line=dict(color="#ff4d9d", width=1.5)
            )
        )

    fig.update_layout(
        height=520,
        template="plotly_dark",
        paper_bgcolor="#080d18",
        plot_bgcolor="#080d18",
        hovermode="x unified",
        xaxis_title="Date / Time",
        yaxis_title="Stock Price",
        legend=dict(orientation="h", y=1.08)
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # =================================================
    # TRADING SIGNAL
    # =================================================

    st.divider()

    st.subheader("🤖 AI TRADING SIGNAL")

    signal, score, reason, color = get_trading_signal(data)

    if signal == "BUY":

        st.success(
            "🟢 BUY SIGNAL - Positive technical trend"
        )

    elif signal == "SELL":

        st.error(
            "🔴 SELL SIGNAL - Negative technical trend"
        )

    else:

        st.warning(
            "🟡 HOLD SIGNAL - Wait and watch"
        )

    st.markdown(f"### Signal: {signal}")

    st.write(f"Reason: {reason}")

    st.metric(
        "Technical Score",
        f"{score} / 4"
    )

    # =================================================
    # ENTRY STOP LOSS TARGET
    # =================================================

    st.subheader("🎯 Entry Price & Risk Management")

    entry, stop_loss, target, ratio = calculate_risk(
        data,
        signal
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Entry Price",
        f"{entry:,.2f}"
    )

    c2.metric(
        "Stop Loss",
        f"{stop_loss:,.2f}"
    )

    c3.metric(
        "Target Price",
        f"{target:,.2f}"
    )

    c4.metric(
        "Risk Reward",
        f"1 : {ratio:.2f}"
    )

    st.caption(
        "These are illustrative ATR-based levels, not personalized trade orders. "
        "For HOLD, the displayed levels are reference levels only."
    )

    # =================================================
    # INDICATORS
    # =================================================

    st.divider()

    st.subheader("📉 Technical Indicators")

    a, b, c, d = st.columns(4)

    a.metric(
        "RSI",
        f"{latest['RSI']:.2f}"
    )

    b.metric(
        "EMA 20",
        f"{latest['EMA20']:.2f}"
    )

    c.metric(
        "SMA 20",
        f"{latest['SMA20']:.2f}"
    )

    d.metric(
        "MACD",
        f"{latest['MACD']:.2f}"
    )

    # =================================================
    # RSI STATUS
    # =================================================

    if latest["RSI"] >= 70:

        st.warning("RSI: Potentially overbought")

    elif latest["RSI"] <= 30:

        st.info("RSI: Potentially oversold")

    else:

        st.info("RSI: Middle range")

    # =================================================
    # HISTORICAL DATA
    # =================================================

    st.divider()

    with st.expander("📋 Historical Stock Data"):

        st.dataframe(
            data.sort_index(ascending=False),
            use_container_width=True
        )

        csv = data.to_csv().encode("utf-8")

        st.download_button(
            "⬇️ Download CSV",
            data=csv,
            file_name=f"{symbol}_stock_data.csv",
            mime="text/csv"
        )

    # =================================================
    # FOOTER
    # =================================================

    st.divider()

    st.caption(
        f"Last available data point: {data.index[-1]}"
    )

    st.caption(
        "Disclaimer: BUY/HOLD/SELL signals are rule-based technical indicators, "
        "not guaranteed predictions. Data may be delayed or unavailable. "
        "This application is educational and does not execute trades."
    )

else:

    st.info(
        "👈 Select a market or search for a stock from the sidebar."
    )

    st.markdown("""
    ### 🌍 GLOBAL STOCK MARKET

    - India Stock Market
    - USA Stock Market
    - Global Stock Search
    - BUY / HOLD / SELL Signals
    - Entry Price / Stop Loss / Target
    - Technical Indicators
    - Historical Data
    """)
