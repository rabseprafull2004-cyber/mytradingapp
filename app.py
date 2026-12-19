import streamlit as st
import pandas as pd
import numpy as np
import time
from streamlit_autorefresh import st_autorefresh
from streamlit_lightweight_charts import renderLightweightCharts
from broker_api import BrokerConnector

st.set_page_config(page_title="Pro Scalper", layout="centered", initial_sidebar_state="collapsed")
st_autorefresh(interval=1000, key="live_tick_refresh")

# Mobile Broker UI Styling
st.markdown("""
<style>
    header[data-testid="stHeader"], footer { display: none !important; }
    .stApp { background-color: #0b0e11 !important; color: #eaecef !important; font-family: sans-serif; }
    .block-container {
        padding: 0.6rem 0.7rem 0.9rem 0.7rem !important;
        max-width: 400px !important;
        margin: 0.4rem auto !important;
        background-color: #11151c;
        border: 1px solid #2b3139;
        border-radius: 20px;
    }
    div[data-testid="stHorizontalBlock"] {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        gap: 6px !important;
        align-items: center !important;
    }
    div[data-testid="column"] { min-width: 0 !important; flex: 1 1 auto !important; }
    .stButton > button {
        background-color: #1e2329 !important;
        color: #eaecef !important;
        border: 1px solid #2b3139 !important;
        border-radius: 8px !important;
        padding: 3px 6px !important;
        font-size: 11px !important;
        font-weight: 700 !important;
        min-height: 34px !important;
    }
    .stButton > button[kind="primary"] {
        background-color: #0ecb81 !important;
        color: #0b0e11 !important;
        border: none !important;
    }
    div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) .stButton > button[kind="primary"] {
        background-color: #f6465d !important;
        color: #ffffff !important;
    }
    hr { margin: 6px 0 !important; border-color: #2b3139 !important; }
    p { margin-bottom: 0 !important; }
</style>
""", unsafe_allow_html=True)

if "mode" not in st.session_state:
    st.session_state.mode = "PAPER"
if "selected_index" not in st.session_state:
    st.session_state.selected_index = "NIFTY"
if "spots" not in st.session_state:
    st.session_state.spots = {"NIFTY": 25728.55, "SENSEX": 83654.40}
if "candles_history" not in st.session_state:
    now_ts = int(time.time())
    st.session_state.candles_history = {
        "NIFTY": [{"time": now_ts - (30 - i) * 60, "open": 25710 + i * 0.5, "high": 25720 + i * 0.5, "low": 25705 + i * 0.5, "close": 25715 + i * 0.5} for i in range(30)],
        "SENSEX": [{"time": now_ts - (30 - i) * 60, "open": 83600 + i * 1.5, "high": 83620 + i * 1.5, "low": 83590 + i * 1.5, "close": 83610 + i * 1.5} for i in range(30)]
    }
if "locked_lots" not in st.session_state:
    st.session_state.locked_lots = {"NIFTY": 1, "SENSEX": 1}
if "active_tab" not in st.session_state:
    st.session_state.active_tab = "STRIKES"
if "open_positions" not in st.session_state:
    st.session_state.open_positions = []
if "order_history" not in st.session_state:
    st.session_state.order_history = []

broker = BrokerConnector(mode=st.session_state.mode)
LOT_MULTIPLIER = {"NIFTY": 65, "SENSEX": 20}

st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)
spots = st.session_state.spots

for k in ["NIFTY", "SENSEX"]:
    last_c = st.session_state.candles_history[k][-1]
    new_p = spots[k]
    last_c["close"] = new_p
    last_c["high"] = max(last_c["high"], new_p)
    last_c["low"] = min(last_c["low"], new_p)

for pos in list(st.session_state.open_positions):
    p_idx = pos["index"]
    curr_spot = spots[p_idx]
    curr_ltp = broker.get_option_ltp(p_idx, curr_spot, pos["strike"], pos["opt_type"])
    pos["ltp"] = curr_ltp
    pnl = round((curr_ltp - pos["entry_price"]) * pos["qty"], 2)

    if pos["tsl_active"]:
        if pos["opt_type"] == "CE" and curr_spot > pos["best_spot"]:
            diff = curr_spot - pos["best_spot"]
            pos["sl_spot"] = round(pos["sl_spot"] + diff, 1)
            pos["best_spot"] = curr_spot
        elif pos["opt_type"] == "PE" and curr_spot < pos["best_spot"]:
            diff = pos["best_spot"] - curr_spot
            pos["sl_spot"] = round(pos["sl_spot"] - diff, 1)
            pos["best_spot"] = curr_spot

    hit_reason = None
    if pos["opt_type"] == "CE":
        if curr_spot <= pos["sl_spot"]:
            hit_reason = "SL HIT"
        elif curr_spot >= pos["tgt_spot"]:
            hit_reason = "TARGET HIT"
    else:
        if curr_spot >= pos["sl_spot"]:
            hit_reason = "SL HIT"
        elif curr_spot <= pos["tgt_spot"]:
            hit_reason = "TARGET HIT"

    if hit_reason:
        broker.exit_market_order(pos["order_id"], pos["symbol"], pos["qty"], curr_ltp)
        st.session_state.order_history.append({**pos, "exit_price": curr_ltp, "pnl": pnl, "status": hit_reason})
        st.session_state.open_positions.remove(pos)
        st.toast(f"{pos['symbol']}: {hit_reason}")

# 1. TOP BAR
t1, t2 = st.columns([2, 1])
t1.caption(f"Current Expiry: **{broker.get_current_expiry(st.session_state.selected_index)}**")
with t2:
    st.session_state.mode = st.selectbox("Mode", ["PAPER", "REAL"], index=0 if st.session_state.mode == "PAPER" else 1, label_visibility="collapsed")

n_col, s_col = st.columns(2)
with n_col:
    if st.button(f"{'🟢 ' if st.session_state.selected_index == 'NIFTY' else ''}NIFTY {spots['NIFTY']:,.2f}", use_container_width=True, type="primary" if st.session_state.selected_index == "NIFTY" else "secondary"):
        st.session_state.selected_index = "NIFTY"
        st.rerun()
with s_col:
    if st.button(f"{'🟢 ' if st.session_state.selected_index == 'SENSEX' else ''}SENSEX {spots['SENSEX']:,.2f}", use_container_width=True, type="primary" if st.session_state.selected_index == "SENSEX" else "secondary"):
        st.session_state.selected_index = "SENSEX"
        st.rerun()

idx = st.session_state.selected_index
spot_val = spots[idx]
step = 50 if idx == "NIFTY" else 100
atm = round(spot_val / step) * step
expiry = broker.get_current_expiry(idx)

# SCREEN 1: 4-OTM STRIKES
if st.session_state.active_tab == "STRIKES":
    l1, l2, l3 = st.columns([1.8, 1.5, 1.3])
    l1.caption(f"🔒 **Lots ({idx}):**")
    new_lot = l2.number_input("Lots", min_value=1, max_value=100, value=st.session_state.locked_lots[idx], step=1, key=f"lot_{idx}", label_visibility="collapsed")
    if new_lot != st.session_state.locked_lots[idx]:
        st.session_state.locked_lots[idx] = new_lot
    l3.caption(f"Qty: **{st.session_state.locked_lots[idx] * LOT_MULTIPLIER[idx]}**")

    col_ce, col_pe = st.columns(2)
    with col_ce:
        st.caption("**🟩 CALL (CE)**")
        for i in range(1, 5):
            strike = atm + (i * step)
            ltp = broker.get_option_ltp(idx, spot_val, strike, "CE")
            c_info, c_btn = st.columns([1.6, 1])
            c_info.caption(f"**{strike} CE**\n₹{ltp}")
            if c_btn.button("BUY", key=f"buy_ce_{i}", type="primary", use_container_width=True):
                res = broker.place_market_order(idx, expiry, strike, "CE", st.session_state.locked_lots[idx], LOT_MULTIPLIER[idx], ltp)
                res.update({"index": idx, "spot_entry": spot_val, "best_spot": spot_val, "sl_spot": round(spot_val - (step * 0.5), 1), "tgt_spot": round(spot_val + step, 1), "tsl_active": False, "ltp": ltp})
                st.session_state.open_positions.append(res)
                st.rerun()

    with col_pe:
        st.caption("**🟥 PUT (PE)**")
        for i in range(1, 5):
            strike = atm - (i * step)
            ltp = broker.get_option_ltp(idx, spot_val, strike, "PE")
            p_info, p_btn = st.columns([1.6, 1])
            p_info.caption(f"**{strike} PE**\n₹{ltp}")
            if p_btn.button("BUY", key=f"buy_pe_{i}", type="primary", use_container_width=True):
                res = broker.place_market_order(idx, expiry, strike, "PE", st.session_state.locked_lots[idx], LOT_MULTIPLIER[idx], ltp)
                res.update({"index": idx, "spot_entry": spot_val, "best_spot": spot_val, "sl_spot": round(spot_val + (step * 0.5), 1), "tgt_spot": round(spot_val - step, 1), "tsl_active": False, "ltp": ltp})
                st.session_state.open_positions.append(res)
                st.rerun()

    if st.session_state.open_positions:
        latest = st.session_state.open_positions[-1]
        pnl = round((latest["ltp"] - latest["entry_price"]) * latest["qty"], 2)
        p_icon = "🟢" if pnl >= 0 else "🔴"
        st.markdown("---")
        ex1, ex2, ex3 = st.columns([2.2, 1, 1.2])
        ex1.caption(f"**{latest['symbol']}**\n{p_icon} **₹{pnl}**")
        if ex2.button("EXIT", key="s1_exit", use_container_width=True):
            broker.exit_market_order(latest["order_id"], latest["symbol"], latest["qty"], latest["ltp"])
            st.session_state.order_history.append({**latest, "exit_price": latest["ltp"], "pnl": pnl, "status": "EXITED"})
            st.session_state.open_positions.remove(latest)
            st.rerun()
        if ex3.button("EXIT ALL", key="s1_exit_all", type="primary", use_container_width=True):
            for p in list(st.session_state.open_positions):
                p_pnl = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
                broker.exit_market_order(p["order_id"], p["symbol"], p["qty"], p["ltp"])
                st.session_state.order_history.append({**p, "exit_price": p["ltp"], "pnl": p_pnl, "status": "EXIT ALL"})
            st.session_state.open_positions.clear()
            st.rerun()

# SCREEN 2: SPOT CHART
elif st.session_state.active_tab == "CHARTS":
    idx_positions = [p for p in st.session_state.open_positions if p["index"] == idx]
    price_lines = []
    if idx_positions:
        active_p = idx_positions[-1]
        price_lines = [
            {"price": active_p["tgt_spot"], "color": "#0ecb81", "lineWidth": 2, "lineStyle": 2, "axisLabelVisible": True, "title": "TARGET"},
