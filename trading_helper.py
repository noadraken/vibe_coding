import streamlit as st
import pandas as pd
import os
import requests
from datetime import datetime

# Alpha Vantage API key (use environment variable or your provided key)
ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "O3TN9TVX9HRCUOWS")

# File to store journal data
JOURNAL_FILE = "trading_journal.csv"

# Initialize journal if not exists
if not os.path.exists(JOURNAL_FILE):
    df = pd.DataFrame(columns=["Date", "Ticker", "Liquidity", "Position", "Entry Price", "Exit Price", "Risk to Reward Ratio", "Outcome"])
    df.to_csv(JOURNAL_FILE, index=False)

st.title("📈 Trading Helper & Journal")

# --- PART 1: Strategy Validator ---
st.header("1. Strategy Validator")

# Default criteria (user can add more)
if 'criteria' not in st.session_state:
    st.session_state.criteria = [
        {"name": "Daily Timeframe", "weight": 3, "options": ["Select", "Bullish", "Bearish"], "selected": "Select", "met": False},
        {"name": "1 Hour Timeframe", "weight": 2, "options": ["Select", "FVG", "Order Block"], "selected": "Select", "met": False},
        {"name": "15 Minutes Timeframe", "weight": 1, "options": ["Select", "Wick Sweep", "Body Sweep", "No Sweep"], "selected": "Select", "met": False}
    ]

# Display and edit criteria
st.subheader("Trading Criteria")
for i, crit in enumerate(st.session_state.criteria):
    col1, col2, col3, col4, col5 = st.columns([3, 1, 2, 1, 1])
    crit["name"] = col1.text_input(f"Criteria {i+1}", crit["name"], key=f"name_{i}")
    crit["weight"] = col2.selectbox(f"Weight {i+1}", [1, 2, 3], index=crit["weight"]-1, key=f"weight_{i}")
    crit["selected"] = col3.selectbox(f"Select {i+1}", crit["options"], index=crit["options"].index(crit["selected"]), key=f"selected_{i}")
    crit["met"] = col4.checkbox("Met", crit["met"], key=f"met_{i}")
    if col5.button("Remove", key=f"remove_{i}"):
        st.session_state.criteria.pop(i)
        st.rerun()

# Add new criterion
st.subheader("Add New Criterion")
new_name = st.text_input("Criterion Name")
new_weight = st.selectbox("Weight", [1, 2, 3])
new_options = st.text_input("Options (comma-separated, e.g., Select,Option1,Option2)")
if st.button("Add Criterion"):
    if new_name and new_options:
        options_list = [opt.strip() for opt in new_options.split(",")]
        st.session_state.criteria.append({"name": new_name, "weight": new_weight, "options": options_list, "selected": options_list[0] if options_list else "Select", "met": False})
        st.rerun()

# Calculate Success Probability
total_weights = sum(c["weight"] for c in st.session_state.criteria)
met_weights = sum(c["weight"] for c in st.session_state.criteria if c["met"])
probability = (met_weights / total_weights * 100) if total_weights > 0 else 0

st.subheader(f"Success Probability: {probability:.1f}%")

# --- PART 2: Integrated Journal ---
st.header("2. Trading Journal")

# Form to add new trade
st.subheader("Add New Trade")
with st.form("add_trade"):
    date = st.date_input("Date", datetime.today())
    ticker = st.text_input("Ticker")
    liquidity = st.number_input("Liquidity", min_value=0.0, step=0.01)
    position = st.selectbox("Position", ["Long", "Short"])
    entry = st.number_input("Entry Price", min_value=0.0, step=0.01)
    exit_price = st.number_input("Exit Price", min_value=0.0, step=0.01)
    rr = st.number_input("Risk to Reward Ratio", min_value=0.0, step=0.1)
    outcome = st.selectbox("Outcome", ["Win", "Lose"])
    submitted = st.form_submit_button("Add Trade")

    if submitted and ticker:
        new_row = {
            "Date": date,
            "Ticker": ticker,
            "Liquidity": liquidity,
            "Position": position,
            "Entry Price": entry,
            "Exit Price": exit_price,
            "Risk to Reward Ratio": rr,
            "Outcome": outcome
        }
        df = pd.read_csv(JOURNAL_FILE)
        df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
        df.to_csv(JOURNAL_FILE, index=False)
        st.success("Trade added!")

# --- PART 3: Lot Size Tracker ---
st.header("3. Lot Size Tracker")
tracker_ticker = st.text_input("Ticker for live price", value="")
if st.button("Fetch Market Price"):
    if tracker_ticker:
        url = f"https://www.alphavantage.co/query?function=GLOBAL_QUOTE&symbol={tracker_ticker}&apikey={ALPHA_VANTAGE_API_KEY}"
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            quote = data.get("Global Quote", {})
            price = quote.get("05. price")
            if price:
                st.session_state["live_price"] = float(price)
            else:
                st.error("Price not available. Check symbol or quota.")
        else:
            st.error("Failed to fetch data from Alpha Vantage.")
    else:
        st.error("Please enter a ticker symbol.")

live_price = st.session_state.get("live_price", None)
if live_price is not None:
    st.success(f"Live price for {tracker_ticker}: {live_price}")

with st.form("lot_form"):
    risk_amount = st.number_input("Risk amount ($)", min_value=0.01, step=0.01, value=100.0)
    stop_loss_distance = st.number_input("Stoploss distance", min_value=0.01, step=0.01)
    leverage = st.number_input("Leverage", min_value=1.0, step=0.1, value=1.0)
    lot_submitted = st.form_submit_button("Calculate Lot Size")

    if lot_submitted:
        if risk_amount <= 0 or stop_loss_distance <= 0 or leverage <= 0:
            st.error("Please enter positive values for risk amount, stoploss distance, and leverage.")
        else:
            leverage_factor = max(leverage, 1.0)
            lot_size = risk_amount / stop_loss_distance
            usd_trade_size = lot_size * live_price if live_price is not None else 0
            usd_trade_size_leveraged = usd_trade_size * leverage_factor

            st.write(f"Risk amount: ${risk_amount:.2f}")
            st.write(f"Lot size needed to lose risk amount: {lot_size:.4f} units")
            st.write(f"Unleveraged position value: ${usd_trade_size:.2f}")
            st.write(f"Leverage: {leverage_factor}x")
            st.write(f"Position value with leverage: ${usd_trade_size_leveraged:.2f}")
            if live_price is not None:
                st.write(f"Live price: ${live_price:.4f}")

# Display journal
st.subheader("Trade History")
df = pd.read_csv(JOURNAL_FILE)
# Ensure all columns exist
required_columns = ["Date", "Ticker", "Liquidity", "Position", "Entry Price", "Exit Price", "Risk to Reward Ratio", "Outcome"]
for col in required_columns:
    if col not in df.columns:
        df[col] = "" if col in ["Date", "Ticker", "Position", "Outcome"] else 0.0
if not df.empty:
    # Add delete buttons
    for i, row in df.iterrows():
        col1, col2 = st.columns([0.9, 0.1])
        with col1:
            st.write(f"**{row['Date']} - {row['Ticker']}**: Liquidity: {row['Liquidity']:.2f}, Position: {row['Position']}, Entry: {row['Entry Price']:.2f}, Exit: {row['Exit Price']:.2f}, R:R: {row['Risk to Reward Ratio']:.2f}, Outcome: {row['Outcome']}")
        with col2:
            if st.button("Delete", key=f"delete_{i}"):
                df = df.drop(i).reset_index(drop=True)
                df.to_csv(JOURNAL_FILE, index=False)
                st.rerun()
    # Summary stats (updated)
    total_trades = len(df)
    winning_trades = len(df[df["Outcome"] == "Win"])
    win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
    st.subheader("Performance Summary")
    st.write(f"Total Trades: {total_trades}")
    st.write(f"Win Rate: {win_rate:.1f}%")
else:
    st.info("No trades recorded yet.")
