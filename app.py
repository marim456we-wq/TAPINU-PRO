import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import pytz
from datetime import datetime, time

# =========================================================
# TAPINU PRO — read-only market dashboard
# Data provider: Yahoo Finance via yfinance (not exchange feed)
# No broker connection, no real orders, no guaranteed live data.
# =========================================================

st.set_page_config(
    page_title="TAPINU PRO | Market Terminal",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

IST = pytz.timezone("Asia/Kolkata")

SYMBOLS = {
    "NIFTY 50": "^NSEI",
    "SENSEX": "^BSESN",
    "BANK NIFTY": "^NSEBANK",
    "TCS": "TCS.NS",
    "RELIANCE": "RELIANCE.NS",
    "INFOSYS": "INFY.NS",
    "NCC": "NCC.NS",
    "HDFC BANK": "HDFCBANK.NS",
    "ICICI BANK": "ICICIBANK.NS",
    "STATE BANK OF INDIA": "SBIN.NS",
    "ITC": "ITC.NS",
    "BHARTI AIRTEL": "BHARTIARTL.NS",
    "WIPRO": "WIPRO.NS",
    "LT": "LT.NS",
}

DEFAULT_WATCHLIST = ["TCS", "RELIANCE", "INFOSYS", "NCC", "NIFTY 50"]

# -------------------- Theme --------------------
st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp { background: #08111f; color: #e5edf7; }
[data-testid="stHeader"] { background: rgba(8,17,31,.96); }
[data-testid="stSidebar"] { background: #0e1a2b; border-right: 1px solid #24364d; }
.block-container { max-width: 1500px; padding-top: 1.25rem; padding-bottom: 2rem; }
h1,h2,h3 { color: #f4f7fb !important; letter-spacing: -.02em; }
p, label, [data-testid="stCaptionContainer"] { color: #aab9cc; }
[data-testid="stMetric"] {
    background: #101f33; border: 1px solid #263b55;
    padding: 13px 15px; border-radius: 13px;
}
[data-testid="stMetricLabel"] { color: #9fb0c5 !important; }
[data-testid="stMetricValue"] { color: #f8fafc !important; }
[data-testid="stMetricDelta"] { font-size: .9rem; }
div.stButton > button {
    border-radius: 10px; min-height: 2.6rem;
    border: 1px solid #35506f; font-weight: 650;
}
div.stButton > button[kind="primary"] {
    background: #176b52; border-color: #218566; color: white;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: #101f33; border: 1px solid #263b55; border-radius: 14px;
}
hr { border-color: #263b55; }
[data-testid="stChatMessage"] { background: #102139; border: 1px solid #263b55; border-radius: 12px; }
small { color: #91a4bb; }
</style>
""", unsafe_allow_html=True)


def now_ist():
    return datetime.now(IST)


def market_status():
    """Indicative weekday/time check only; exchange holidays are not included."""
    current = now_ist()
    if current.weekday() >= 5:
        return "CLOSED"
    if time(9, 15) <= current.time() <= time(15, 30):
        return "SCHEDULED HOURS"
    return "CLOSED"


def resolve_symbol(label_or_symbol):
    value = str(label_or_symbol).strip().upper()
    if value in SYMBOLS:
        return SYMBOLS[value]
    if value.startswith("^") or "." in value:
        return value
    return value + ".NS"


# -------------------- Market data --------------------
@st.cache_data(ttl=30, show_spinner=False)
def fetch_market_data(symbol):
    ticker = yf.Ticker(symbol)

    # Daily history is used for the previous completed session and indicators.
    daily = ticker.history(
        period="6mo",
        interval="1d",
        auto_adjust=False,
        actions=False,
    )
    if daily is None or daily.empty:
        raise ValueError("Yahoo Finance returned no daily history for this symbol.")

    daily = daily.dropna(subset=["Close"]).copy()
    if len(daily) < 2:
        raise ValueError("Not enough daily history to calculate previous close.")

    # Normalize timestamps to exchange-local date for today's-bar detection.
    last_daily_index = daily.index[-1]
    if getattr(last_daily_index, "tzinfo", None) is not None:
        last_daily_date = last_daily_index.tz_convert(IST).date()
    else:
        last_daily_date = last_daily_index.date()

    today = now_ist().date()
    daily_last_close = float(daily["Close"].iloc[-1])

    # If today's daily candle exists, the prior row is previous session close.
    # Otherwise, latest completed daily row is the last available close and
    # the row before it is its comparison session.
    previous_close = float(daily["Close"].iloc[-2])

    intraday = ticker.history(
        period="1d",
        interval="1m",
        auto_adjust=False,
        actions=False,
    )
    if intraday is None:
        intraday = pd.DataFrame()
    if not intraday.empty:
        intraday = intraday.dropna(subset=["Close"]).copy()

    price = daily_last_close
    source = "LAST AVAILABLE DAILY CLOSE"
    chart = daily.tail(90).copy()
    chart_kind = "DAILY"

    if not intraday.empty:
        last_tick_index = intraday.index[-1]
        if getattr(last_tick_index, "tzinfo", None) is not None:
            last_tick_time = last_tick_index.tz_convert(IST)
        else:
            last_tick_time = IST.localize(last_tick_index.to_pydatetime())

        age_seconds = (now_ist() - last_tick_time).total_seconds()
        tick_is_today = last_tick_time.date() == today

        # Use intraday quote only during scheduled hours and only if recent.
        # Yahoo data can be delayed; the UI labels it as Yahoo data, not exchange-live.
        if (
            market_status() == "SCHEDULED HOURS"
            and tick_is_today
            and 0 <= age_seconds <= 600
        ):
            price = float(intraday["Close"].iloc[-1])
            source = "LATEST AVAILABLE INTRADAY DATA"
            chart = intraday.copy()
            chart_kind = "INTRADAY"

    if not np.isfinite(price) or price <= 0:
        raise ValueError("Provider returned an invalid price.")
    if not np.isfinite(previous_close) or previous_close <= 0:
        raise ValueError("Provider returned an invalid previous close.")

    # If the provider's latest daily row is not today's bar, then it is
    # already the last completed session; previous_close remains row -2.
    return {
        "price": price,
        "previous_close": previous_close,
        "daily": daily,
        "intraday": intraday,
        "chart": chart,
        "chart_kind": chart_kind,
        "source": source,
        "last_daily_date": str(last_daily_date),
    }


# -------------------- Indicators --------------------
def add_indicators(frame):
    df = frame.copy()
    close = df["Close"].astype(float)

    df["SMA20"] = close.rolling(20, min_periods=20).mean()
    df["SMA50"] = close.rolling(50, min_periods=50).mean()
    df["EMA20"] = close.ewm(span=20, adjust=False).mean()

    delta = close.diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    avg_gain = gains.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI14"] = 100 - (100 / (1 + rs))

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    df["MACD"] = ema12 - ema26
    df["MACD_SIGNAL"] = df["MACD"].ewm(span=9, adjust=False).mean()
    df["MACD_HIST"] = df["MACD"] - df["MACD_SIGNAL"]

    return df


def technical_signal(df):
    row = df.iloc[-1]
    fields = [row.get("Close"), row.get("EMA20"), row.get("RSI14"),
              row.get("MACD"), row.get("MACD_SIGNAL")]
    if not np.isfinite(np.array(fields, dtype=float)).all():
        return "HOLD", 0, "Insufficient history for all indicators."

    bullish = 0
    bearish = 0
    if row["Close"] > row["EMA20"]:
        bullish += 1
    else:
        bearish += 1

    if row["RSI14"] > 50:
        bullish += 1
    elif row["RSI14"] < 50:
        bearish += 1

    if row["MACD"] > row["MACD_SIGNAL"]:
        bullish += 1
    else:
        bearish += 1

    if bullish >= 2 and row["RSI14"] < 70:
        return "BUY BIAS", bullish, "More bullish than bearish indicator checks."
    if bearish >= 2 and row["RSI14"] > 30:
        return "SELL BIAS", bearish, "More bearish than bullish indicator checks."
    return "NEUTRAL", max(bullish, bearish), "Indicators are mixed; no clear bias."


def money(value):
    return f"₹{value:,.2f}"


# -------------------- Session state --------------------
if "watchlist" not in st.session_state:
    st.session_state.watchlist = DEFAULT_WATCHLIST.copy()
if "paper_holdings" not in st.session_state:
    st.session_state.paper_holdings = []
if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {"role": "assistant", "content":
         "Vanakkam! I can explain the selected stock's available price, RSI, EMA, SMA and MACD. "
         "I use the data shown in this app; I do not place orders or provide guaranteed predictions."}
    ]


# -------------------- Sidebar navigation --------------------
with st.sidebar:
    st.markdown("# 📈 TAPINU")
    st.caption("PRO • READ-ONLY MARKET TERMINAL")
    st.divider()
    page = st.radio(
        "WORKSPACE",
        ["Dashboard", "Market Watch", "Stock Analysis", "Virtual Portfolio", "TAPINU Assistant"],
        label_visibility="collapsed",
    )
    st.divider()
    status = market_status()
    if status == "SCHEDULED HOURS":
        st.success("Scheduled market hours")
    else:
        st.info("Market closed / outside scheduled hours")
    st.caption(now_ist().strftime("%d %b %Y • %H:%M:%S IST"))
    st.caption("Weekday schedule only; exchange holidays are not checked.")
    st.divider()
    st.caption("Data: Yahoo Finance via yfinance")
    st.caption("No broker connected • No real orders")


# -------------------- Header and selected instrument --------------------
st.title("TAPINU PRO")
st.caption("Indian market overview • Technical indicators • Read-only data")

index_options = list(SYMBOLS.keys())
default_index = index_options.index("TCS")
selected_label = st.selectbox(
    "SELECT INSTRUMENT",
    index_options,
    index=default_index,
    key="selected_instrument",
)
symbol = SYMBOLS[selected_label]

# User can enter a custom Yahoo Finance symbol if needed.
with st.expander("Use another Yahoo Finance symbol"):
    custom_symbol = st.text_input(
        "Ticker (example: TCS.NS or ^NSEI)",
        placeholder="Enter Yahoo Finance ticker",
    )
    if custom_symbol.strip():
        symbol = resolve_symbol(custom_symbol)
        selected_label = custom_symbol.strip().upper()

# -------------------- Fetch selected instrument --------------------
try:
    with st.spinner("Fetching available market data..."):
        market_data = fetch_market_data(symbol)

    price = market_data["price"]
    previous_close = market_data["previous_close"]
    absolute_change = price - previous_close
    percent_change = (absolute_change / previous_close) * 100

    daily_indicators = add_indicators(market_data["daily"])
    signal, confirmations, signal_reason = technical_signal(daily_indicators)
    latest = daily_indicators.iloc[-1]

    # -------------------- Dashboard --------------------
    if page == "Dashboard":
        st.subheader("Market overview")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(selected_label, money(price), f"{absolute_change:+,.2f} ({percent_change:+.2f}%)")
        c2.metric("Previous close", money(previous_close))
        rsi_value = latest["RSI14"]
        c3.metric("RSI (14)", f"{rsi_value:.1f}" if pd.notna(rsi_value) else "N/A")
        ema_value = latest["EMA20"]
        c4.metric("EMA (20)", money(ema_value) if pd.notna(ema_value) else "N/A")

        st.caption(
            f"Price status: {market_data['source']} • "
            f"Chart: {market_data['chart_kind']} • "
            f"Last daily bar date: {market_data['last_daily_date']}"
        )

        st.divider()
        left, right = st.columns([2.2, 1])
        with left:
            st.subheader("Price chart")
            chart = market_data["chart"].copy()
            chart["EMA20"] = chart["Close"].ewm(span=20, adjust=False).mean()
            fig = go.Figure()
            if {"Open", "High", "Low", "Close"}.issubset(chart.columns):
                fig.add_trace(go.Candlestick(
                    x=chart.index, open=chart["Open"], high=chart["High"],
                    low=chart["Low"], close=chart["Close"], name="Price"
                ))
            else:
                fig.add_trace(go.Scatter(
                    x=chart.index, y=chart["Close"], mode="lines",
                    name="Price", line=dict(color="#22c58b", width=2)
                ))
            fig.add_trace(go.Scatter(
                x=chart.index, y=chart["EMA20"], mode="lines",
                name="EMA20", line=dict(color="#4f8cff", width=1.6)
            ))
            fig.update_layout(
                template="plotly_dark", height=440,
                paper_bgcolor="#101f33", plot_bgcolor="#101f33",
                xaxis_rangeslider_visible=False, hovermode="x unified",
                margin=dict(l=10, r=10, t=25, b=10),
                legend=dict(orientation="h"),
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
            st.write(signal_reason)
            st.caption("Educational indicator summary, not a trade instruction.")
            st.divider()
            st.write("**Indicator snapshot**")
            st.write(f"RSI 14: {latest['RSI14']:.2f}" if pd.notna(latest["RSI14"]) else "RSI 14: N/A")
            st.write(f"MACD: {latest['MACD']:.3f}" if pd.notna(latest["MACD"]) else "MACD: N/A")
            st.write(f"Signal: {latest['MACD_SIGNAL']:.3f}" if pd.notna(latest["MACD_SIGNAL"]) else "Signal: N/A")

        st.divider()
        st.subheader("Market indices")
        index_names = ["NIFTY 50", "SENSEX", "BANK NIFTY"]
        index_cols = st.columns(3)
        for col, name in zip(index_cols, index_names):
            try:
                idx = fetch_market_data(SYMBOLS[name])
                idx_change = idx["price"] - idx["previous_close"]
                idx_pct = idx_change / idx["previous_close"] * 100
                col.metric(name, f"{idx['price']:,.2f}", f"{idx_pct:+.2f}%")
            except Exception:
                col.metric(name, "Unavailable", "No provider data")

    # -------------------- Market Watch --------------------
    elif page == "Market Watch":
        st.subheader("Market watchlist")
        st.write("Select an instrument to view its current available data.")
        add_col, remove_col = st.columns([2, 1])
        with add_col:
            add_name = st.selectbox("Add to watchlist", list(SYMBOLS.keys()), key="watch_add")
        with remove_col:
            st.write("")
            st.write("")
            if st.button("＋ Add", use_container_width=True):
                if add_name not in st.session_state.watchlist:
                    st.session_state.watchlist.append(add_name)
                    st.rerun()

        rows = []
        for name in st.session_state.watchlist:
            try:
                item = fetch_market_data(SYMBOLS[name])
                diff = item["price"] - item["previous_close"]
                pct = diff / item["previous_close"] * 100
                rows.append({
                    "Instrument": name,
                    "Last available": round(item["price"], 2),
                    "Previous close": round(item["previous_close"], 2),
                    "Change %": round(pct, 2),
                    "Data": item["source"],
                })
            except Exception:
                rows.append({
                    "Instrument": name, "Last available": None,
                    "Previous close": None, "Change %": None,
                    "Data": "Unavailable",
                })
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        remove_name = st.selectbox(
            "Remove item", ["—"] + st.session_state.watchlist, key="watch_remove"
        )
        if st.button("Remove selected") and remove_name != "—":
            st.session_state.watchlist.remove(remove_name)
            st.rerun()

    # -------------------- Stock Analysis --------------------
    elif page == "Stock Analysis":
        st.subheader(f"Technical analysis • {selected_label}")
        st.caption("Indicators are calculated from daily historical candles.")
        metric_cols = st.columns(4)
        for col, label, key in [
            (metric_cols[0], "SMA 20", "SMA20"),
            (metric_cols[1], "SMA 50", "SMA50"),
            (metric_cols[2], "EMA 20", "EMA20"),
            (metric_cols[3], "RSI 14", "RSI14"),
        ]:
            val = latest[key]
            col.metric(label, f"{val:.2f}" if pd.notna(val) else "N/A")

        rsi_fig = go.Figure()
        rsi_fig.add_trace(go.Scatter(
            x=daily_indicators.index, y=daily_indicators["RSI14"],
            name="RSI 14", line=dict(color="#a78bfa", width=2)
        ))
        rsi_fig.add_hline(y=70, line_dash="dash", line_color="#ef6464")
        rsi_fig.add_hline(y=30, line_dash="dash", line_color="#22c58b")
        rsi_fig.update_layout(
            template="plotly_dark", height=300, yaxis=dict(range=[0, 100]),
            paper_bgcolor="#101f33", plot_bgcolor="#101f33",
        )
        st.plotly_chart(rsi_fig, use_container_width=True)

        macd_fig = go.Figure()
        macd_fig.add_trace(go.Scatter(
            x=daily_indicators.index, y=daily_indicators["MACD"], name="MACD"
        ))
        macd_fig.add_trace(go.Scatter(
            x=daily_indicators.index, y=daily_indicators["MACD_SIGNAL"], name="Signal"
        ))
        macd_fig.update_layout(
            template="plotly_dark", height=300,
            paper_bgcolor="#101f33", plot_bgcolor="#101f33",
        )
        st.plotly_chart(macd_fig, use_container_width=True)
        st.subheader("Recent indicator values")
        st.dataframe(
            daily_indicators[["Close", "SMA20", "SMA50", "EMA20", "RSI14", "MACD", "MACD_SIGNAL"]].tail(20),
            use_container_width=True,
        )

    # -------------------- Virtual Portfolio --------------------
    elif page == "Virtual Portfolio":
        st.subheader("Virtual portfolio")
        st.info("Practice-only tracker. It does not connect to a broker or place real orders.")
        with st.form("add_virtual_holding"):
            hold_name = st.selectbox("Instrument", list(SYMBOLS.keys()))
            quantity = st.number_input("Virtual quantity", min_value=0.0, value=1.0, step=1.0)
            average_price = st.number_input("Your practice average price (₹)", min_value=0.0, value=0.0, step=1.0)
            submitted = st.form_submit_button("Add virtual holding")
        if submitted:
            if quantity > 0 and average_price > 0:
                st.session_state.paper_holdings.append({
                    "name": hold_name,
                    "quantity": float(quantity),
                    "average_price": float(average_price),
                })
                st.success("Virtual holding added to this browser session.")
                st.rerun()
            else:
                st.warning("Enter a quantity and average price greater than zero.")

        if st.session_state.paper_holdings:
            portfolio_rows = []
            total_value = 0.0
            total_cost = 0.0
            for holding in st.session_state.paper_holdings:
                try:
                    quote = fetch_market_data(SYMBOLS[holding["name"]])
                    ltp = quote["price"]
                    value = ltp * holding["quantity"]
                    cost = holding["average_price"] * holding["quantity"]
                    pnl = value - cost
                    total_value += value
                    total_cost += cost
                    portfolio_rows.append({
                        "Instrument": holding["name"],
                        "Qty": holding["quantity"],
                        "Practice average": holding["average_price"],
                        "Last available price": round(ltp, 2),
                        "Virtual value": round(value, 2),
                        "Virtual P/L": round(pnl, 2),
                    })
                except Exception:
                    portfolio_rows.append({
                        "Instrument": holding["name"],
                        "Qty": holding["quantity"],
                        "Practice average": holding["average_price"],
                        "Last available price": None,
                        "Virtual value": None,
                        "Virtual P/L": None,
                    })
            a, b, c = st.columns(3)
            a.metric("Virtual value", money(total_value))
            b.metric("Practice cost", money(total_cost))
            bdelta = total_value - total_cost
            c.metric("Virtual P/L", money(bdelta), f"{(bdelta / total_cost * 100):+.2f}%" if total_cost else None)
            st.dataframe(pd.DataFrame(portfolio_rows), use_container_width=True, hide_index=True)
            if st.button("Clear virtual portfolio"):
                st.session_state.paper_holdings = []
                st.rerun()
        else:
            st.write("No virtual holdings added yet.")

    # -------------------- Assistant --------------------
    elif page == "TAPINU Assistant":
        st.subheader("TAPINU Assistant")
        st.caption("Rule-based help using the selected instrument's current app data. Not a generative AI service.")
        for message in st.session_state.chat_history:
            with st.chat_message(message["role"]):
                st.write(message["content"])

        question = st.chat_input("Ask about price, RSI, EMA, SMA or MACD")
        if question:
            st.session_state.chat_history.append({"role": "user", "content": question})
            q = question.lower()
            if "price" in q or "விலை" in q:
                answer = f"{selected_label}: last available price is {money(price)}. Previous close: {money(previous_close)}. Data label: {market_data['source']}."
            elif "rsi" in q:
                answer = f"RSI 14 is {latest['RSI14']:.2f}." if pd.notna(latest["RSI14"]) else "RSI is unavailable because more history is needed."
            elif "macd" in q:
                answer = f"MACD is {latest['MACD']:.3f}; signal line is {latest['MACD_SIGNAL']:.3f}."
            elif "ema" in q or "sma" in q:
                answer = f"EMA20: {latest['EMA20']:.2f}; SMA20: {latest['SMA20']:.2f}." 
            elif "buy" in q or "sell" in q or "signal" in q:
                answer = f"Current indicator summary: {signal}. {confirmations}/3 checks aligned. {signal_reason} This is not a recommendation or guarantee."
            else:
                answer = "I can explain this app's available price, previous close, RSI 14, EMA 20, SMA 20 and MACD. Try asking one of those."
            st.session_state.chat_history.append({"role": "assistant", "content": answer})
            st.rerun()

except Exception as exc:
    st.error("Market data could not be loaded.")
    st.warning("No random or hardcoded price is displayed. Check the ticker or try again later.")
    st.code(str(exc))

# -------------------- Footer / refresh --------------------
st.divider()
refresh_col, note_col = st.columns([1, 3])
with refresh_col:
    if st.button("↻ Refresh market data", type="primary", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
with note_col:
    st.caption(
        "TAPINU PRO • Read-only educational dashboard • "
        "Yahoo Finance data can be delayed, incomplete or unavailable."
    )
