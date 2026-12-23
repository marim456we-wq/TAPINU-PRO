
import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime
from streamlit_autorefresh import st_autorefresh

# =========================================
# TAPINU PRO - GLOBAL STOCK MARKET
# =========================================

st.set_page_config(
    page_title="TAPINU PRO",
    page_icon="📈",
    layout="wide"
)

st_autorefresh(interval=15000, key="refresh")

# =========================================
# DESIGN
# =========================================

st.markdown("""
<style>
.stApp {
    background-color: #080d18;
    color: white;
}
[data-testid="stSidebar"] {
    background-color: #101827;
}
.block-container {
    padding-top: 1.5rem;
}
.metric-box {
    background: #111c2e;
    border: 1px solid #26364f;
    padding: 15px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

st.title("📈 TAPINU PRO")
st.caption("GLOBAL STOCK MARKET MONITOR | AI-ASSISTED ANALYSIS")

# =========================================
# STOCK LISTS
# =========================================

INDIA_STOCKS = {
    "Reliance": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "Infosys": "INFY.NS",
    "HDFC Bank": "HDFCBANK.NS",
    "ICICI Bank": "ICICIBANK.NS",
    "SBI": "SBIN.NS",
    "Wipro": "WIPRO.NS",
    "ITC": "ITC.NS",
    "Tata Motors PV": "TMPV.NS",
    "Tata Motors CV": "TMCV.NS",
    "Tata Steel": "TATASTEEL.NS",
    "Maruti Suzuki": "MARUTI.NS",
    "Adani Enterprises": "ADANIENT.NS",
    "Bharti Airtel": "BHARTIARTL.NS",
    "Axis Bank": "AXISBANK.NS"
}

USA_STOCKS = {
    "Apple": "AAPL",
    "Microsoft": "MSFT",
    "NVIDIA": "NVDA",
    "Tesla": "TSLA",
    "Amazon": "AMZN",
    "Google": "GOOGL",
    "Meta": "META",
    "Netflix": "NFLX",
    "AMD": "AMD",
    "Intel": "INTC",
    "Walmart": "WMT"
}

# =========================================
# GLOBAL STOCK SEARCH
# =========================================

@st.cache_data(ttl=60)
def search_stocks(query):

    try:
        result = yf.Search(
            query,
            max_results=20,
            news_count=0
        )

        choices = {}

        for item in result.quotes:

            symbol = item.get("symbol")

            if symbol:

                name = (
                    item.get("shortname")
                    or item.get("longname")
                    or symbol
                )

                choices[f"{name} ({symbol})"] = symbol

        return choices

    except Exception:
        return {}

# =========================================
# GET STOCK DATA
# =========================================

@st.cache_data(ttl=30)
def get_stock_data(symbol, period, interval):

    try:

        stock = yf.Ticker(symbol)

        data = stock.history(
            period=period,
            interval=interval,
            auto_adjust=False
        )

        if data.empty:
            return pd.DataFrame()

        data = data.dropna(subset=["Close"])

        return data

    except Exception:
        return pd.DataFrame()

# =========================================
# TECHNICAL INDICATORS
# =========================================

def calculate_indicators(data):

    df = data.copy()

    close = df["Close"]

    df["SMA20"] = close.rolling(20).mean()

    df["SMA50"] = close.rolling(50).mean()

    df["EMA20"] = close.ewm(
        span=20,
        adjust=False
    ).mean()

    delta = close.diff()

    gain = delta.clip(lower=0).rolling(14).mean()

    loss = (-delta.clip(upper=0)).rolling(14).mean()

    rs = gain / loss.replace(0, np.nan)

    df["RSI"] = 100 - (100 / (1 + rs))

    ema12 = close.ewm(span=12).mean()

    ema26 = close.ewm(span=26).mean()

    df["MACD"] = ema12 - ema26

    df["MACD_SIGNAL"] = df["MACD"].ewm(
        span=9
    ).mean()

    return df

# =========================================
# SIDEBAR
# =========================================

st.sidebar.header("🌍 GLOBAL STOCK SEARCH")

market = st.sidebar.selectbox(
    "Select Market",
    ["Global Search", "India", "USA"]
)

ticker = ""
company = ""
currency = "USD"

if market == "India":

    company = st.sidebar.selectbox(
        "Indian Stocks",
        list(INDIA_STOCKS.keys())
    )

    ticker = INDIA_STOCKS[company]

    currency = "INR"

elif market == "USA":

    company = st.sidebar.selectbox(
        "USA Stocks",
        list(USA_STOCKS.keys())
    )

    ticker = USA_STOCKS[company]

    currency = "USD"

search = st.sidebar.text_input(
    "Search worldwide company",
    placeholder="Toyota, Samsung, Apple, AAPL"
)

if search.strip():

    results = search_stocks(search.strip())

    if results:

        selected = st.sidebar.selectbox(
            "Search results",
            list(results.keys())
        )

        ticker = results[selected]

        company = selected

        currency = (
            "INR"
            if ticker.endswith((".NS", ".BO"))
            else "USD"
        )

    else:

        st.sidebar.warning("No matching company found.")

        manual = st.sidebar.text_input(
            "Enter exact Yahoo ticker"
        )

        if manual.strip():

            ticker = manual.strip().upper()

            company = ticker

            currency = (
                "INR"
                if ticker.endswith((".NS", ".BO"))
                else "USD"
            )

period_choice = st.sidebar.selectbox(
    "Chart Period",
    [
        "1 Day",
        "5 Days",
        "1 Month",
        "3 Months",
        "6 Months",
        "1 Year",
        "2 Years"
    ]
)

periods = {
    "1 Day": ("1d", "1m"),
    "5 Days": ("5d", "5m"),
    "1 Month": ("1mo", "1d"),
    "3 Months": ("3mo", "1d"),
    "6 Months": ("6mo", "1d"),
    "1 Year": ("1y", "1d"),
    "2 Years": ("2y", "1d")
}

period, interval = periods[period_choice]

st.sidebar.info("Auto refresh: 15 seconds")

# =========================================
# LOAD DATA
# =========================================

if not ticker:

    st.info(
        "Select a market or search for a company "
        "to display its stock chart."
    )

    st.stop()

st.subheader(f"{company} | {ticker}")

st.caption(
    "Last refresh: "
    + datetime.now().strftime("%d-%m-%Y %H:%M:%S")
)

with st.spinner("Loading stock market data..."):

    data = get_stock_data(
        ticker,
        period,
        interval
    )

if data.empty:

    st.error(
        f"Unable to load stock data for {ticker}."
    )

    st.warning(
        "Check the ticker or try again later. "
        "Yahoo Finance coverage may vary."
    )

    st.stop()

data = calculate_indicators(data)

last = data.iloc[-1]

price = float(last["Close"])

previous = (
    float(data["Close"].iloc[-2])
    if len(data) > 1
    else price
)

change = price - previous

change_percent = (
    change / previous * 100
    if previous else 0
)

# =========================================
# PRICE DISPLAY
# =========================================

prefix = "₹" if currency == "INR" else "$"

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Latest Price",
    f"{prefix}{price:,.2f}",
    f"{change:+.2f} ({change_percent:+.2f}%)"
)

col2.metric(
    "High",
    f"{prefix}{float(last['High']):,.2f}"
)

col3.metric(
    "Low",
    f"{prefix}{float(last['Low']):,.2f}"
)

col4.metric(
    "Volume",
    f"{int(last['Volume']):,}"
    if pd.notna(last["Volume"])
    else "N/A"
)

st.divider()

# =========================================
# GREEN MOVING LINE CHART
# =========================================

st.subheader("📈 LIVE STOCK PRICE GRAPH")

st.caption(
    "Green line displays available stock prices. "
    "It updates when fresh market data is received."
)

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
        fillcolor="rgba(0,255,102,0.08)",
        hovertemplate=(
            "Time: %{x}<br>"
            "Price: %{y:.2f}"
            "<extra></extra>"
        )
    )
)

fig.update_layout(
    template="plotly_dark",
    height=550,
    paper_bgcolor="#080d18",
    plot_bgcolor="#080d18",
    showlegend=False,
    hovermode="x unified",
    margin=dict(
        l=10,
        r=10,
        t=20,
        b=10
    ),
    xaxis_title="Date / Time",
    yaxis_title=f"Price ({currency})",
    uirevision=ticker + period_choice
)

fig.update_xaxes(
    showgrid=True,
    gridcolor="#1c2a40",
    rangeslider_visible=False
)

fig.update_yaxes(
    showgrid=True,
    gridcolor="#1c2a40"
)

st.plotly_chart(
    fig,
    use_container_width=True
)

# =========================================
# TECHNICAL ANALYSIS
# =========================================

st.divider()

st.subheader("🧠 TECHNICAL ANALYSIS")

score = 0

if pd.notna(last["EMA20"]) and price > last["EMA20"]:
    score += 1

if pd.notna(last["SMA50"]) and price > last["SMA50"]:
    score += 1

if pd.notna(last["RSI"]):

    if 50 < last["RSI"] < 70:
        score += 1

    elif last["RSI"] < 40:
        score -= 1

if pd.notna(last["MACD"]) and pd.notna(last["MACD_SIGNAL"]):

    if last["MACD"] > last["MACD_SIGNAL"]:
        score += 1
    else:
        score -= 1

if score >= 2:
    st.success("BUY BIAS")

elif score <= -1:
    st.error("SELL BIAS")

else:
    st.info("NEUTRAL")

a, b, c, d = st.columns(4)

a.metric(
    "RSI 14",
    f"{last['RSI']:.2f}"
    if pd.notna(last["RSI"])
    else "N/A"
)

b.metric(
    "SMA 20",
    f"{prefix}{last['SMA20']:.2f}"
    if pd.notna(last["SMA20"])
    else "N/A"
)

c.metric(
    "SMA 50",
    f"{prefix}{last['SMA50']:.2f}"
    if pd.notna(last["SMA50"])
    else "N/A"
)

d.metric(
    "EMA 20",
    f"{prefix}{last['EMA20']:.2f}"
    if pd.notna(last["EMA20"])
    else "N/A"
)

# =========================================
# HISTORICAL DATA
# =========================================

with st.expander("📋 Historical Stock Data"):

    history = data[
        ["Open", "High", "Low", "Close", "Volume"]
    ].tail(100)

    st.dataframe(
        history,
        use_container_width=True
    )

    st.download_button(
        "Download CSV",
        history.to_csv().encode("utf-8"),
        file_name="stock_history.csv",
        mime="text/csv"
    )

# =========================================
# FOOTER
# =========================================

st.divider()

st.caption(
    "TAPINU PRO | Educational stock monitoring dashboard. "
    "No broker connection or real orders. "
    "Yahoo Finance data may be delayed or unavailable. "
    "15-second refresh does not guarantee real-time exchange prices. "
    "Technical indicators are not guaranteed predictions."
)
