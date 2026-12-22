# TAPINU PRO — Read-only Market Dashboard

A Streamlit stock-market dashboard for educational and monitoring use.

## Included
- Market dashboard for selected Indian tickers and indices
- Yahoo Finance data via `yfinance`
- Daily history and available intraday data
- Candlestick/line chart with EMA
- SMA20, SMA50, EMA20, RSI14 and MACD
- Indicator summary (BUY BIAS / SELL BIAS / NEUTRAL)
- Editable watchlist
- Virtual portfolio tracker (session-only; no real orders)
- Rule-based TAPINU Assistant
- Refresh and caching

## Important limitations
- No broker is connected.
- This app is read-only and cannot place, modify, or cancel orders.
- Yahoo Finance is not an exchange-certified real-time feed. Data can be delayed,
  incomplete, rate-limited, or unavailable.
- Market-hours display checks weekdays and NSE-style hours only; it does not
  include the official exchange holiday calendar.
- Technical indicators are educational summaries, not investment advice or
  guaranteed predictions.
- Login/signup is intentionally not included in this starter project. Do not
  collect passwords or personal information in an unsecured Streamlit form.
  Add a properly managed authentication provider before making a public
  multi-user deployment.
- Virtual portfolio data is held in Streamlit session state and is not a
  permanent database.

## Run locally
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Install dependencies:

   `pip install -r requirements.txt`

4. Start the app:

   `streamlit run app.py`

## Deploy with Streamlit Community Cloud
1. Push `app.py`, `requirements.txt`, and `README.md` to a GitHub repository.
2. In Streamlit Community Cloud, create an app from that repository.
3. Select `app.py` as the main file.
4. Deploy.

## Add another stock
Edit the `SYMBOLS` dictionary in `app.py`. Use the exact Yahoo Finance ticker,
for example `TCS.NS`, `INFY.NS`, or `^NSEI`.

## Troubleshooting
- If a symbol shows no data, confirm the Yahoo Finance ticker spelling.
- If intraday data is unavailable, the app falls back to the last available
  daily close and clearly labels the source.
- If Yahoo Finance rate-limits requests, wait and refresh later.
