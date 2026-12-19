import streamlit as st
import pandas as pd
import numpy as np
import time
from streamlit_autorefresh import st_autorefresh
from streamlit_lightweight_charts import renderLightweightCharts
from broker_api import BrokerConnector

st.set_page_config(page_title="Pro Scalper", layout="centered", initial_sidebar_state="collapsed")

# दर १ सेकंदाला लाइव्ह अपडेट
st_autorefresh(interval=1000, key="live_tick_refresh")

# मोबाईल स्केचनुसार डार्क-थीम आणि कॉम्पॅक्ट CSS
st.markdown("""
<style>
    .block-container { padding-top: 0.6rem; padding-bottom: 0.8rem; max-width: 460px; }
    div[data-testid="stHorizontalBlock"] { gap: 0.35rem; }
    .stButton > button { padding: 0.32rem 0.45rem; font-weight: 600; border-radius: 7px; font-size: 0.84rem; }
</style>
""", unsafe_allow_html=True)

# --- Persistent States ---
if "mode" not in st.session_state:
    st.session_state.mode = "PAPER"
if "selected_index" not in st.session_state:
    st.session_state.selected_index = "NIFTY"
if "spots" not in st.session_state:
    st.session_state.spots = {"NIFTY": 25728.55, "SENSEX": 83654.40}
if "candles_history" not in st.session_state:
    now_ts = int(time.time())
    st.session_state.candles_history = {
        "NIFTY": [{"time": now_ts - (30 - i) * 60, "open": 25710 + i*0.5, "high": 25720 + i*0.5, "low": 25705 + i*0.5, "close": 25715 + i*0.5} for i in range(30)],
        "SENSEX": [{"time": now_ts - (30 - i) * 60, "open": 83600 + i*1.5, "high": 83620 + i*1.5, "low": 83590 + i*1.5, "close": 83610 + i*1.5} for i in range(30)]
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

# --- LIVE TICK UPDATE ---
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
        if curr_spot <= pos["sl_spot"]: hit_reason = "SL HIT (Market)"
        elif curr_spot >= pos["tgt_spot"]: hit_reason = "TARGET HIT (Market)"
    else:
        if curr_spot >= pos["sl_spot"]: hit_reason = "SL HIT (Market)"
        elif curr_spot <= pos["tgt_spot"]: hit_reason = "TARGET HIT (Market)"

    if hit_reason:
        broker.exit_market_order(pos["order_id"], pos["symbol"], pos["qty"], curr_ltp)
        st.session_state.order_history.append({**pos, "exit_price": curr_ltp, "pnl": pnl, "status": hit_reason})
        st.session_state.open_positions.remove(pos)
        st.toast(f"⚡ {pos['symbol']} closed: {hit_reason}")

# --- 1. TOP BAR ---
c_m1, c_m2 = st.columns([2, 1])
with c_m1:
    st.caption(f"Current Expiry: **{broker.get_current_expiry(st.session_state.selected_index)}**")
with c_m2:
    st.session_state.mode = st.selectbox("Mode", ["PAPER", "REAL"], index=0 if st.session_state.mode == "PAPER" else 1, label_visibility="collapsed")

c_n, c_s = st.columns(2)
with c_n:
    if st.button(f"{'🟢 ' if st.session_state.selected_index == 'NIFTY' else ''}NIFTY {spots['NIFTY']:,.2f}", use_container_width=True, type="primary" if st.session_state.selected_index == "NIFTY" else "secondary"):
        st.session_state.selected_index = "NIFTY"
        st.rerun()
with c_s:
    if st.button(f"{'🟢 ' if st.session_state.selected_index == 'SENSEX' else ''}SENSEX {spots['SENSEX']:,.2f}", use_container_width=True, type="primary" if st.session_state.selected_index == "SENSEX" else "secondary"):
        st.session_state.selected_index = "SENSEX"
        st.rerun()

idx = st.session_state.selected_index
spot_val = spots[idx]
step = 50 if idx == "NIFTY" else 100
atm = round(spot_val / step) * step
expiry = broker.get_current_expiry(idx)

# --- SCREEN 1: 4-OTM STRIKES + BOTTOM EXIT BAR ---
if st.session_state.active_tab == "STRIKES":
    l1, l2, l3 = st.columns([2.2, 1.8, 1.5])
    l1.write(f"🔒 **Lots ({idx}):**")
    new_lot = l2.number_input("Lots", min_value=1, max_value=100, value=st.session_state.locked_lots[idx], step=1, key=f"lot_{idx}", label_visibility="collapsed")
    if new_lot != st.session_state.locked_lots[idx]:
        st.session_state.locked_lots[idx] = new_lot
    l3.caption(f"Qty: **{st.session_state.locked_lots[idx] * LOT_MULTIPLIER[idx]}**")

    col_ce, col_pe = st.columns(2)
    with col_ce:
        st.markdown("**🟩 CALL (CE)**")
        for i in range(1, 5):
            strike = atm + (i * step)
            ltp = broker.get_option_ltp(idx, spot_val, strike, "CE")
            if st.button(f"{strike} CE | ₹{ltp}  [BUY]", key=f"ce_{i}", use_container_width=True):
                res = broker.place_market_order(idx, expiry, strike, "CE", st.session_state.locked_lots[idx], LOT_MULTIPLIER[idx], ltp)
                res.update({"index": idx, "spot_entry": spot_val, "best_spot": spot_val, "sl_spot": round(spot_val - (step * 0.5), 1), "tgt_spot": round(spot_val + step, 1), "tsl_active": False, "ltp": ltp})
                st.session_state.open_positions.append(res)
                st.rerun()

    with col_pe:
        st.markdown("**🟥 PUT (PE)**")
        for i in range(1, 5):
            strike = atm - (i * step)
            ltp = broker.get_option_ltp(idx, spot_val, strike, "PE")
            if st.button(f"{strike} PE | ₹{ltp}  [BUY]", key=f"pe_{i}", use_container_width=True):
                res = broker.place_market_order(idx, expiry, strike, "PE", st.session_state.locked_lots[idx], LOT_MULTIPLIER[idx], ltp)
                res.update({"index": idx, "spot_entry": spot_val, "best_spot": spot_val, "sl_spot": round(spot_val + (step * 0.5), 1), "tgt_spot": round(spot_val - step, 1), "tsl_active": False, "ltp": ltp})
                st.session_state.open_positions.append(res)
                st.rerun()

    if st.session_state.open_positions:
        latest = st.session_state.open_positions[-1]
        pnl = round((latest["ltp"] - latest["entry_price"]) * latest["qty"], 2)
        pnl_icon = "🟢" if pnl >= 0 else "🔴"
        
        st.markdown("---")
        ex1, ex2, ex3 = st.columns([2.4, 1, 1.2])
        ex1.write(f"**{latest['symbol']}**\n{pnl_icon} P&L: **₹{pnl}**")
        if ex2.button("Exit", key="s1_exit", use_container_width=True):
            broker.exit_market_order(latest["order_id"], latest["symbol"], latest["qty"], latest["ltp"])
            st.session_state.order_history.append({**latest, "exit_price": latest["ltp"], "pnl": pnl, "status": "EXITED"})
            st.session_state.open_positions.remove(latest)
            st.rerun()
        if ex3.button("Exit All", key="s1_exit_all", type="primary", use_container_width=True):
            for p in list(st.session_state.open_positions):
                p_pnl = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
                broker.exit_market_order(p["order_id"], p["symbol"], p["qty"], p["ltp"])
                st.session_state.order_history.append({**p, "exit_price": p["ltp"], "pnl": p_pnl, "status": "EXIT ALL"})
            st.session_state.open_positions.clear()
            st.rerun()

# --- SCREEN 2: SPOT CHART + SL/TARGET/TSL + SLIM EXIT BAR ---
elif st.session_state.active_tab == "CHARTS":
    idx_positions = [p for p in st.session_state.open_positions if p["index"] == idx]
    price_lines = []
    if idx_positions:
        active_p = idx_positions[-1]
        price_lines = [
            {"price": active_p["tgt_spot"], "color": "#00e676", "lineWidth": 2, "lineStyle": 2, "axisLabelVisible": True, "title": "TARGET"},
            {"price": active_p["spot_entry"], "color": "#00b0ff", "lineWidth": 2, "lineStyle": 0, "axisLabelVisible": True, "title": f"ENTRY: {active_p['symbol']}"},
            {"price": active_p["sl_spot"], "color": "#ff5252", "lineWidth": 2, "lineStyle": 2, "axisLabelVisible": True, "title": "SL"},
        ]

    chart_options = {
        "height": 370,
        "layout": {"background": {"type": "solid", "color": "#0e1117"}, "textColor": "#d1d4dc"},
        "grid": {"vertLines": {"color": "#1f242d"}, "horzLines": {"color": "#1f242d"}},
        "timeScale": {"timeVisible": True, "secondsVisible": False}
    }
    renderLightweightCharts([{"chart": chart_options, "series": [{"type": "Candlestick", "data": st.session_state.candles_history[idx], "priceLines": price_lines}]}], key=f"tv_chart_{idx}")

    if idx_positions:
        active_p = idx_positions[-1]
        pnl = round((active_p["ltp"] - active_p["entry_price"]) * active_p["qty"], 2)

        sc1, sc2 = st.columns(2)
        active_p["sl_spot"] = sc1.number_input("SL (Spot)", value=float(active_p["sl_spot"]), step=5.0, key="c_sl")
        active_p["tgt_spot"] = sc2.number_input("Target (Spot)", value=float(active_p["tgt_spot"]), step=5.0, key="c_tgt")

        b_info, b_tsl, b_exit = st.columns([2, 1.5, 1])
