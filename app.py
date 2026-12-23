import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import pytz
from datetime import datetime, time
from zoneinfo import ZoneInfo

# ============================================================
# TAPINU PRO | Read-only market terminal
# Yahoo Finance is not an exchange-direct feed. Quotes may be
# delayed, rate-limited, incomplete, or unavailable.
# ============================================================

st.set_page_config(
    page_title="TAPINU PRO | Market Terminal",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = pytz.timezone("Asia/Kolkata")

INDIA_SYMBOLS = {
    "NIFTY 50": "^NSEI",
    "SENSEX": "^BSESN",
    "BANK NIFTY": "^NSEBANK",
    "TCS": "TCS.NS",
    "RELIANCE": "RELIANCE.NS",
    "INFOSYS": "INFY.NS",
    "NCC": "NCC.NS",
    "HDFC BANK": "HDFCBANK.NS",
    "ICICI BANK": "ICICIBANK.NS",
    "SBI": "SBIN.NS",
    "ITC": "ITC.NS",
    "BHARTI AIRTEL": "BHARTIARTL.NS",
    "WIPRO": "WIPRO.NS",
    "LARSEN & TOUBRO": "LT.NS",
    "TATA MOTORS": "TATAMOTORS.NS",
    "ADANI ENTERPRISES": "ADANIENT.NS",
}
US_SYMBOLS = {
    "APPLE": "AAPL",
    "MICROSOFT": "MSFT",
    "NVIDIA": "NVDA",
    "TESLA": "TSLA",
    "AMAZON": "AMZN",
    "ALPHABET": "GOOGL",
    "META": "META",
    "NETFLIX": "NFLX",
}

DEFAULT_WATCHLIST = ["TCS", "RELIANCE", "INFOSYS", "NCC", "NIFTY 50"]

# ---------------------------- Styling ----------------------------
st.markdown("""
<style>
.stApp { background: #07111f; color: #e8eef7; }
[data-testid="stHeader"] { background: rgba(7,17,31,.96); }
[data-testid="stSidebar"] { background: #0b192a; border-right: 1px solid #20354e; }
.block-container { max-width: 1600px; padding-top: 1.2rem; padding-bottom: 2.5rem; }
h1,h2,h3 { color: #f4f7fb !important; letter-spacing: -.025em; }
p, label, [data-testid="stCaptionContainer"] { color: #a8b8cc; }
[data-testid="stMetric"] {
  background: linear-gradient(145deg,#10243a,#0d1c2e);
  border: 1px solid #263d58; padding: 13px 15px; border-radius: 14px;
}
[data-testid="stMetricLabel"] { color: #9db0c8 !important; }
[data-testid="stMetricValue"] { color: #f7fbff !important; }
div.stButton > button { border-radius: 10px; min-height: 2.55rem; font-weight: 650; }
div.stButton > button[kind="primary"] { background: #087f5b; border-color: #15966f; }
div[data-testid="stVerticalBlockBorderWrapper"] {
  background: #0d1d30; border: 1px solid #263d58; border-radius: 14px;
}
hr { border-color: #243850; }
[data-testid="stChatMessage"] { background: #10243a; border: 1px solid #263d58; border-radius: 12px; }
</style>
""", unsafe_allow_html=True)


def now_ist():
    return datetime.now(IST)


def market_status(market):
    """Scheduled-hours indicator only; exchange holidays are not checked."""
    if market == "INDIA":
        current = now_ist()
        if current.weekday() >= 5:
            return False, "CLOSED · WEEKEND"
        opened = time(9, 15) <= current.time() <= time(15, 30)
        return opened, "SCHEDULED HOURS" if opened else "CLOSED · OUTSIDE HOURS"

    current = datetime.now(ZoneInfo("America/New_York"))
    if current.weekday() >= 5:
        return False, "CLOSED · WEEKEND"
    opened = time(9, 30) <= current.time() <= time(16, 0)
    return opened, "SCHEDULED HOURS" if opened else "CLOSED · OUTSIDE HOURS"


def resolve_symbol(value, market):
    value = str(value).strip().upper()
    all_symbols = {**INDIA_SYMBOLS, **US_SYMBOLS}
    if value in all_symbols:
        return all_symbols[value]
    if value.startswith("^") or "." in value:
        return value
    return value if market == "USA" else value + ".NS"


@st.cache_data(ttl=20, show_spinner=False)
def fetch_market_data(symbol):
    ticker = yf.Ticker(symbol)
    daily = ticker.history(period="1y", interval="1d", auto_adjust=False, actions=False)
    if daily is None or daily.empty:
        raise ValueError("No daily history returned for this ticker.")
    daily = daily.dropna(subset=["Close"]).copy()
    if len(daily) < 2:
        raise ValueError("Not enough history to calculate the previous close.")

    intraday = ticker.history(period="1d", interval="1m", auto_adjust=False, actions=False)
    if intraday is None:
        intraday = pd.DataFrame()
    if not intraday.empty:
        intraday = intraday.dropna(subset=["Close"]).copy()

    previous_close = float(daily["Close"].iloc[-2])
    price = float(daily["Close"].iloc[-1])
    source = "LAST AVAILABLE DAILY CLOSE"
    chart = daily.tail(120).copy()
    chart_kind = "DAILY"

    # Only use a recent intraday bar during the relevant local market hours.
    if not intraday.empty:
        last_idx = intraday.index[-1]
        if getattr(last_idx, "tzinfo", None) is not None:
            last_time = last_idx.tz_convert(IST)
        else:
            last_time = IST.localize(last_idx.to_pydatetime())

        age = (now_ist() - last_time).total_seconds()
        is_today = last_time.date() == now_ist().date()
        if is_today and 0 <= age <= 600:
            price = float(intraday["Close"].iloc[-1])
            source = "LATEST AVAILABLE INTRADAY BAR · MAY BE DELAYED"
            chart = intraday.tail(390).copy()
            chart_kind = "INTRADAY"

    if not np.isfinite(price) or price <= 0 or not np.isfinite(previous_close) or previous_close <= 0:
        raise ValueError("Provider returned an invalid price.")

    return {
        "price": price,
        "previous_close": previous_close,
        "daily": daily,
        "intraday": intraday,
        "chart": chart,
        "chart_kind": chart_kind,
        "source": source,
        "last_bar": str(chart.index[-1]),
    }


def add_indicators(frame):
    df = frame.copy()
    close = df["Close"].astype(float)
    df["SMA20"] = close.rolling(20, min_periods=20).mean()
    df["SMA50"] = close.rolling(50, min_periods=50).mean()
    df["EMA20"] = close.ewm(span=20, adjust=False).mean()

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI14"] = 100 - 100 / (1 + rs)

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_SIGNAL"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_HIST"] = df["MACD"] - df["MACD_SIGNAL"]
    return df


def technical_signal(df):
    row = df.iloc[-1]
    needed = [row.get("Close"), row.get("EMA20"), row.get("RSI14"),
              row.get("MACD"), row.get("MACD_SIGNAL")]
    if not np.isfinite(np.asarray(needed, dtype=float)).all():
        return "NEUTRAL", 0, "Not enough valid data for all indicators."

    bullish = int(row["Close"] > row["EMA20"])
    bearish = int(row["Close"] <= row["EMA20"])
    if row["RSI14"] > 50:
        bullish += 1
    elif row["RSI14"] < 50:
        bearish += 1
    if row["MACD"] > row["MACD_SIGNAL"]:
        bullish += 1
    else:
        bearish += 1

    if bullish >= 2 and row["RSI14"] < 70:
        return "BUY BIAS", bullish, "At least two technical checks are bullish."
    if bearish >= 2 and row["RSI14"] > 30:
        return "SELL BIAS", bearish, "At least two technical checks are bearish."
    return "NEUTRAL", max(bullish, bearish), "Indicators are mixed."


def currency(market, value):
    prefix = "₹" if market == "INDIA" else "$"
    return f"{prefix}{value:,.2f}"


# ---------------------------- Session state ----------------------------
if "watchlist" not in st.session_state:
    st.session_state.watchlist = DEFAULT_WATCHLIST.copy()
if "paper_holdings" not in st.session_state:
    st.session_state.paper_holdings = []
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [{
        "role": "assistant",
        "content": "Vanakkam! Ask me about the selected symbol's price, RSI, EMA, SMA or MACD. I explain the indicators shown in this app; I do not place orders."
    }]

# ---------------------------- Sidebar ----------------------------
with st.sidebar:
    st.markdown("# 📈 TAPINU")
    st.caption("PRO · MARKET TERMINAL")
    st.divider()
    page = st.radio(
        "WORKSPACE",
        ["Dashboard", "Market Watch", "Stock Analysis", "Virtual Portfolio", "TAPINU Assistant"],
        label_visibility="collapsed",
    )
    st.divider()
    market = st.selectbox("MARKET", ["INDIA", "USA"])
    is_open, status = market_status(market)
    if is_open:
        st.success(status)
    else:
        st.info(status)
    st.caption(now_ist().strftime("%d %b %Y · %H:%M:%S IST"))
    st.caption("Scheduled hours only; holidays are not checked.")
    st.divider()
    st.caption("Data: Yahoo Finance via yfinance")
    st.caption("Read-only · No broker · No real orders")

# ---------------------------- Main header ----------------------------
st.title("TAPINU PRO")
st.caption("Market overview · Candlestick charts · Technical indicators · Practice portfolio")

catalogue = INDIA_SYMBOLS if market == "INDIA" else US_SYMBOLS
default_name = "TCS" if market == "INDIA" else "APPLE"
labels = list(catalogue.keys())
selected_label = st.selectbox(
    "SELECT INSTRUMENT",
    labels,
    index=labels.index(default_name),
    key=f"instrument_{market}",
)
symbol = catalogue[selected_label]

with st.expander("Search another Yahoo Finance ticker"):
    custom = st.text_input(
        "Ticker symbol",
        placeholder="Example: TCS.NS, ^NSEI, AAPL, MSFT",
    )
    if custom.strip():
        symbol = resolve_symbol(custom, market)
        selected_label = custom.strip().upper()

# Auto-refresh: refreshes the page, not the exchange feed.
try:
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=15000, key="tapinu_auto_refresh")
except ImportError:
    st.warning("Auto-refresh is unavailable. Install streamlit-autorefresh.")

try:
    with st.spinner(f"Loading {symbol} market data..."):
        data = fetch_market_data(symbol)

    price = data["price"]
    previous_close = data["previous_close"]
    change = price - previous_close
    change_pct = change / previous_close * 100
    daily_indicators = add_indicators(data["daily"])
    latest = daily_indicators.iloc[-1]
    signal, confirmations, reason = technical_signal(daily_indicators)

    # ------------------------ Dashboard ------------------------
    if page == "Dashboard":
        st.subheader("Market overview")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(selected_label, currency(market, price), f"{change:+,.2f} ({change_pct:+.2f}%)")
        c2.metric("Previous close", currency(market, previous_close))
        c3.metric("RSI · 14", f"{latest['RSI14']:.1f}" if pd.notna(latest["RSI14"]) else "N/A")
        c4.metric("EMA · 20", currency(market, latest["EMA20"]) if pd.notna(latest["EMA20"]) else "N/A")
        st.caption(f"Data: {data['source']} · Chart: {data['chart_kind']} · Last bar: {data['last_bar']}")
        st.divider()

        left, right = st.columns([2.25, 1])
        with left:
            st.subheader("Price chart")
            chart = data["chart"].copy()
            chart["EMA20"] = chart["Close"].ewm(span=20, adjust=False).mean()
            fig = go.Figure()
            fig.add_trace(go.Candlestick(
                x=chart.index, open=chart["Open"], high=chart["High"],
                low=chart["Low"], close=chart["Close"], name="Price",
                increasing_line_color="#19c991", decreasing_line_color="#ff647c",
            ))
            fig.add_trace(go.Scatter(
                x=chart.index, y=chart["EMA20"], name="EMA 20",
                line=dict(color="#62a0ff", width=1.7),
            ))
            fig.update_layout(
                template="plotly_dark", height=500,
                paper_bgcolor="#0d1d30", plot_bgcolor="#0d1d30",
                xaxis_rangeslider_visible=False, hovermode="x unified",
                margin=dict(l=8, r=8, t=30, b=8),
                legend=dict(orientation="h", y=1.02),
            )
            st.plotly_chart(fig, use_container_width=True)

        with right:
            st.subheader("Technical bias")
            if signal == "BUY BIAS":
                st.success(signal)
            elif signal == "SELL BIAS":
                st.error(signal)
            else:
                st.warning(signal)
            st.metric("Checks aligned", f"{confirmations}/3")
            st.write(reason)
            st.caption("Indicator-based bias only; not a prediction or trade instruction.")
            st.divider()
            st.write("**Indicator snapshot**")
            for label, key in [("RSI 14", "RSI14"), ("EMA 20", "EMA20"),
                               ("SMA 20", "SMA20"), ("MACD", "MACD")]:
                val = latest[key]
                st.write(f"{label}: {val:.2f}" if pd.notna(val) else f"{label}: N/A")

        st.divider()
        st.subheader("Major indices")
        index_names = ["NIFTY 50", "SENSEX", "BANK NIFTY"] if market == "INDIA" else []
        if index_names:
            cols = st.columns(3)
            for col, name in zip(cols, index_names):
                try:
                    item = fetch_market_data(INDIA_SYMBOLS[name])
                    pct = (item["price"] / item["previous_close"] - 1) * 100
                    col.metric(name, f"{item['price']:,.2f}", f"{pct:+.2f}%")
                except Exception:
                    col.metric(name, "Unavailable")
        else:
            st.info("US index symbols can be added to the custom ticker field.")

    # ------------------------ Market Watch ------------------------
    elif page == "Market Watch":
        st.subheader("Market watchlist")
        watch_catalogue = {**INDIA_SYMBOLS, **US_SYMBOLS}
        add_name = st.selectbox("Add instrument", list(watch_catalogue.keys()))
        if st.button("＋ Add to watchlist", type="primary"):
            if add_name not in st.session_state.watchlist:
                st.session_state.watchlist.append(add_name)
                st.rerun()

        rows = []
        for name in st.session_state.watchlist:
            ticker_symbol = watch_catalogue.get(name, resolve_symbol(name, market))
            try:
                item = fetch_market_data(ticker_symbol)
                diff = item["price"] - item["previous_close"]
                pct = diff / item["previous_close"] * 100
                rows.append({
                    "Instrument": name,
                    "Ticker": ticker_symbol,
                    "Last available": round(item["price"], 2),
                    "Previous close": round(item["previous_close"], 2),
                    "Change %": round(pct, 2),
                    "Data source status": item["source"],
                })
            except Exception:
                rows.append({"Instrument": name, "Ticker": ticker_symbol,
                             "Last available": None, "Previous close": None,
                             "Change %": None, "Data source status": "Unavailable"})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        remove_name = st.selectbox("Remove instrument", ["—"] + st.session_state.watchlist)
        if st.button("Remove selected") and remove_name != "—":
            st.session_state.watchlist.remove(remove_name)
            st.rerun()

    # ------------------------ Stock Analysis ------------------------
    elif page == "Stock Analysis":
        st.subheader(f"Technical analysis · {selected_label}")
        st.caption("Indicators below are calculated from daily historical candles.")
        cols = st.columns(4)
        for col, label, key in zip(
            cols, ["SMA 20", "SMA 50", "EMA 20", "RSI 14"],
            ["SMA20", "SMA50", "EMA20", "RSI14"],
        ):
            val = latest[key]
            col.metric(label, f"{val:.2f}" if pd.notna(val) else "N/A")

        rsi_fig = go.Figure()
        rsi_fig.add_trace(go.Scatter(
            x=daily_indicators.index, y=daily_indicators["RSI14"],
            name="RSI 14", line=dict(color="#a78bfa", width=2),
        ))
        rsi_fig.add_hline(y=70, line_dash="dash", line_color="#ff647c")
        rsi_fig.add_hline(y=30, line_dash="dash", line_color="#19c991")
        rsi_fig.update_layout(
            template="plotly_dark", height=280, yaxis=dict(range=[0, 100]),
            paper_bgcolor="#0d1d30", plot_bgcolor="#0d1d30",
        )
        st.plotly_chart(rsi_fig, use_container_width=True)

        macd_fig = go.Figure()
        macd_fig.add_trace(go.Scatter(x=daily_indicators.index, y=daily_indicators["MACD"], name="MACD"))
        macd_fig.add_trace(go.Scatter(x=daily_indicators.index, y=daily_indicators["MACD_SIGNAL"], name="Signal"))
        macd_fig.add_trace(go.Bar(x=daily_indicators.index, y=daily_indicators["MACD_HIST"], name="Histogram"))
        macd_fig.update_layout(
            template="plotly_dark", height=280,
            paper_bgcolor="#0d1d30", plot_bgcolor="#0d1d30",
        )
        st.plotly_chart(macd_fig, use_container_width=True)
        st.subheader("Recent indicator values")
        st.dataframe(
            daily_indicators[["Close", "SMA20", "SMA50", "EMA20", "RSI14", "MACD", "MACD_SIGNAL"]].tail(25),
            use_container_width=True,
        )

    # ------------------------ Virtual Portfolio ------------------------
    elif page == "Virtual Portfolio":
        st.subheader("Virtual portfolio")
        st.info("Practice-only tracker. It does not connect to a broker or place real orders.")
        with st.form("add_virtual_holding"):
            portfolio_market = st.selectbox("Instrument market", ["INDIA", "USA"])
            portfolio_map = INDIA_SYMBOLS if portfolio_market == "INDIA" else US_SYMBOLS
            hold_name = st.selectbox("Instrument", list(portfolio_map.keys()))
            quantity = st.number_input("Practice quantity", min_value=0.0, value=1.0, step=1.0)
            avg_price = st.number_input("Practice average price", min_value=0.0, value=0.0, step=1.0)
            submitted = st.form_submit_button("Add virtual holding")
        if submitted:
            if quantity > 0 and avg_price > 0:
                st.session_state.paper_holdings.append({
                    "name": hold_name, "market": portfolio_market,
                    "symbol": portfolio_map[hold_name],
                    "quantity": float(quantity), "average_price": float(avg_price),
                })
                st.success("Virtual holding added for this session.")
                st.rerun()
            else:
                st.warning("Enter quantity and average price above zero.")

        if st.session_state.paper_holdings:
            rows = []
            total_value = 0.0
            total_cost = 0.0
            for holding in st.session_state.paper_holdings:
                try:
                    quote = fetch_market_data(holding["symbol"])
                    ltp = quote["price"]
                    value = ltp * holding["quantity"]
                    cost = holding["average_price"] * holding["quantity"]
                    pnl = value - cost
                    total_value += value
                    total_cost += cost
                    rows.append({
                        "Instrument": holding["name"], "Market": holding["market"],
                        "Qty": holding["quantity"], "Average": holding["average_price"],
                        "Last available": round(ltp, 2), "Virtual value": round(value, 2),
                        "Virtual P/L": round(pnl, 2),
                    })
                except Exception:
                    rows.append({"Instrument": holding["name"], "Market": holding["market"],
                                 "Qty": holding["quantity"], "Average": holding["average_price"],
                                 "Last available": None, "Virtual value": None, "Virtual P/L": None})
            a, b, c = st.columns(3)
            a.metric("Virtual value (mixed currencies)", f"{total_value:,.2f}")
            b.metric("Practice cost (mixed currencies)", f"{total_cost:,.2f}")
            c.metric("Virtual P/L (mixed currencies)", f"{total_value-total_cost:+,.2f}")
            st.caption("Do not combine INR and USD values as a single financial total; rows retain their original market currency.")
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            if st.button("Clear virtual portfolio"):
                st.session_state.paper_holdings = []
                st.rerun()
        else:
            st.write("No virtual holdings added yet.")

    # ------------------------ Assistant ------------------------
    elif page == "TAPINU Assistant":
        st.subheader("TAPINU Assistant")
        st.caption("Rule-based helper using the selected symbol's data in this app.")
        for message in st.session_state.chat_history:
            with st.chat_message(message["role"]):
                st.write(message["content"])

        question = st.chat_input("Ask about price, RSI, EMA, SMA or MACD")
        if question:
            st.session_state.chat_history.append({"role": "user", "content": question})
            q = question.lower()
            if "price" in q:
                answer = f"{selected_label}: last available price is {currency(market, price)}. Previous close: {currency(market, previous_close)}. {data['source']}."
            elif "rsi" in q:
                answer = f"RSI 14 is {latest['RSI14']:.2f}." if pd.notna(latest["RSI14"]) else "RSI is unavailable."
            elif "macd" in q:
                answer = f"MACD is {latest['MACD']:.3f}; signal line is {latest['MACD_SIGNAL']:.3f}."
            elif "ema" in q or "sma" in q:
                answer = f"EMA20: {latest['EMA20']:.2f}; SMA20: {latest['SMA20']:.2f}."
            elif any(word in q for word in ["buy", "sell", "signal"]):
                answer = f"Current technical bias: {signal}. {confirmations}/3 checks aligned. {reason} This is not a recommendation."
            else:
                answer = "I can explain the displayed price, RSI, EMA, SMA and MACD. Try asking about one of these."
            st.session_state.chat_history.append({"role": "assistant", "content": answer})
            st.rerun()

except Exception as exc:
    st.error(f"Could not load market data for {symbol}.")
    st.warning("No random or hardcoded price is shown. Check the ticker or try again later.")
    st.code(str(exc))

# ---------------------------- Footer ----------------------------
st.divider()
left, right = st.columns([1, 3])
with left:
    if st.button("↻ Refresh market data", type="primary", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
with right:
    st.caption(
        "TAPINU PRO · Read-only educational dashboard · Yahoo Finance data may be delayed, "
        "incomplete or unavailable. Page refresh does not guarantee a new market tick."
    )
