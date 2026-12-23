# TAPINU PRO

A read-only stock market monitoring dashboard built with **Streamlit**, **Python**, **Yahoo Finance (`yfinance`)**, **Pandas**, **NumPy**, and **Plotly**.

TAPINU PRO provides market data views, candlestick charts, technical indicators, a watchlist, a practice-only virtual portfolio, and a simple rule-based assistant.

> **Important:** Yahoo Finance data is not an exchange-direct feed. Prices may be delayed, incomplete, rate-limited, or unavailable. Refreshing the page does not guarantee a new market tick. This app does not connect to a broker or place real orders.

## Features

- India and USA market selection
- Selected stock/index price and previous-close comparison
- Candlestick chart with EMA 20
- Technical indicators: SMA 20, SMA 50, EMA 20, RSI 14, and MACD
- Rule-based BUY BIAS / SELL BIAS / NEUTRAL indicator summary
- Watchlist for supported instruments
- Practice-only virtual portfolio
- Rule-based TAPINU Assistant
- Automatic page refresh (15 seconds, when the refresh component is installed)

## Supported instruments

### India

NIFTY 50, SENSEX, BANK NIFTY, TCS, RELIANCE, INFOSYS, NCC, HDFC BANK, ICICI BANK, SBI, ITC, BHARTI AIRTEL, WIPRO, LARSEN & TOUBRO, TATA MOTORS, and ADANI ENTERPRISES.

### USA

APPLE, MICROSOFT, NVIDIA, TESLA, AMAZON, ALPHABET, META, and NETFLIX.

You can also enter another Yahoo Finance ticker manually, for example `TCS.NS`, `^NSEI`, `AAPL`, or `MSFT`.

## Project files

```text
TAPINU-PRO/
├── app.py
├── requirements.txt
└── README.md
```

## Run locally

### 1. Install Python

Install a supported Python 3 version on your computer.

### 2. Open the project folder

Open the folder containing `app.py` and `requirements.txt` in VS Code or PyCharm.

### 3. Install dependencies

Open the terminal in the project folder and run:

```bash
python -m pip install -r requirements.txt
```

### 4. Start the Streamlit app

```bash
python -m streamlit run app.py
```

Streamlit normally opens the app at:

`http://localhost:8501`

## Deploy using GitHub and Streamlit Community Cloud

1. Upload `app.py`, `requirements.txt`, and `README.md` to the root of your GitHub repository.
2. Commit the files to your selected branch (for example, `main`).
3. Open [Streamlit Community Cloud](https://share.streamlit.io/).
4. Create or select an app and connect your GitHub repository.
5. Set the main file path to `app.py`.
6. Deploy the app.
7. After later code changes, commit and push them to GitHub; Streamlit Cloud should redeploy the app.

## Data and refresh notes

- Market data is fetched from Yahoo Finance using `yfinance`.
- The app caches fetched data briefly to reduce repeated requests.
- The dashboard refresh interval is 15 seconds. This only reruns the app; it does **not** make Yahoo Finance publish a new quote every 15 seconds.
- Intraday data availability depends on the ticker and Yahoo Finance service availability.
- Market status is an indicative weekday/time schedule. Exchange holidays are not checked.
- If a ticker cannot be loaded, the app displays an error instead of inventing or generating a price.

## Technical indicator notes

The displayed technical bias is calculated from three checks:

1. Close price compared with EMA 20
2. RSI 14 compared with 50
3. MACD compared with its signal line

The result is a simple rule-based indicator summary, not a trained machine-learning model, a verified probability, or a guaranteed prediction.

## Disclaimer

TAPINU PRO is an educational, read-only market dashboard. It is not investment advice. It does not execute trades, connect to a broker, or guarantee real-time prices or trading outcomes. Verify market information with an appropriate authorized data provider before making financial decisions.
