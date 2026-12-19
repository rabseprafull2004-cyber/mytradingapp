import streamlit as st
import pandas as pd
import time
from streamlit_autorefresh import st_autorefresh
from streamlit_lightweight_charts import renderLightweightCharts
from broker_api import BrokerConnector

st.set_page_config(page_title="Pro Scalper", layout="centered", initial_sidebar_state="collapsed")
st_autorefresh(interval=1000, key="tick")

st.markdown("""
<style>
header[data-testid="stHeader"], footer { display: none !important; }
.stApp { background-color: #0b0e11 !important; color: #eaecef !important; }
.block-container { padding: 0.5rem 0.6rem !important; max-width: 400px !important; margin: 0.3rem auto !important; background: #11151c; border: 1px solid #2b3139; border-radius: 18px; }
div[data-testid="stHorizontalBlock"] { display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important; gap: 6px !important; align-items: center !important; }
div[data-testid="column"] { min-width: 0 !important; flex: 1 1 auto !important; }
.stButton > button { background: #1e2329 !important; color: #fff !important; border: 1px solid #2b3139 !important; border-radius: 7px !important; padding: 3px 6px !important; font-size: 11px !important; font-weight: 700 !important; min-height: 33px !important; }
.stButton > button[kind="primary"] { background: #0ecb81 !important; color: #0b0e11 !important; border: none !important; }
div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) .stButton > button[kind="primary"] { background: #f6465d !important; color: #fff !important; }
hr { margin: 5px 0 !important; border-color: #2b3139 !important; }
p { margin-bottom: 0 !important; }
</style>
""", unsafe_allow_html=True)

for k, v in [("mode", "PAPER"), ("idx", "NIFTY"), ("tab", "STRIKES"), ("pos", []), ("hist", []), ("lots", {"NIFTY": 1, "SENSEX": 1}), ("spots", {"NIFTY": 25728.55, "SENSEX": 83654.40})]:
    if k not in st.session_state: st.session_state[k] = v

if "candles" not in st.session_state:
    t = int(time.time())
    st.session_state.candles = {
        "NIFTY": [{"time": t - (30-i)*60, "open": 25710+i*0.5, "high": 25720+i*0.5, "low": 25705+i*0.5, "close": 25715+i*0.5} for i in range(30)],
        "SENSEX": [{"time": t - (30-i)*60, "open": 83600+i*1.5, "high": 83620+i*1.5, "low": 83590+i*1.5, "close": 83610+i*1.5} for i in range(30)]
    }

broker = BrokerConnector(mode=st.session_state.mode)
MULT = {"NIFTY": 65, "SENSEX": 20}
st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)
spots = st.session_state.spots

for k in ["NIFTY", "SENSEX"]:
    c = st.session_state.candles[k][-1]
    c["close"] = spots[k]
    c["high"] = max(c["high"], spots[k])
    c["low"] = min(c["low"], spots[k])

for p in list(st.session_state.pos):
    sp = spots[p["index"]]
    p["ltp"] = broker.get_option_ltp(p["index"], sp, p["strike"], p["opt_type"])
    pnl = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
    if p["tsl"]:
        if p["opt_type"] == "CE" and sp > p["best"]:
            p["sl"] = round(p["sl"] + (sp - p["best"]), 1); p["best"] = sp
        elif p["opt_type"] == "PE" and sp < p["best"]:
            p["sl"] = round(p["sl"] - (p["best"] - sp), 1); p["best"] = sp
    hit = ("SL HIT" if sp <= p["sl"] else "TARGET HIT" if sp >= p["tgt"] else None) if p["opt_type"] == "CE" else ("SL HIT" if sp >= p["sl"] else "TARGET HIT" if sp <= p["tgt"] else None)
    if hit:
        broker.exit_market_order(p["order_id"], p["symbol"], p["qty"], p["ltp"])
        st.session_state.hist.append({**p, "exit_price": p["ltp"], "pnl": pnl, "status": hit})
        st.session_state.pos.remove(p)

# TOP BAR
t1, t2 = st.columns([2, 1])
t1.caption(f"Current Expiry: **{broker.get_current_expiry(st.session_state.idx)}**")
st.session_state.mode = t2.selectbox("Mode", ["PAPER", "REAL"], index=0 if st.session_state.mode == "PAPER" else 1, label_visibility="collapsed")

c1, c2 = st.columns(2)
if c1.button(f"{'🟢 ' if st.session_state.idx=='NIFTY' else ''}NIFTY {spots['NIFTY']:,.2f}", use_container_width=True, type="primary" if st.session_state.idx=="NIFTY" else "secondary"):
    st.session_state.idx = "NIFTY"; st.rerun()
if c2.button(f"{'🟢 ' if st.session_state.idx=='SENSEX' else ''}SENSEX {spots['SENSEX']:,.2f}", use_container_width=True, type="primary" if st.session_state.idx=="SENSEX" else "secondary"):
    st.session_state.idx = "SENSEX"; st.rerun()

idx, sp = st.session_state.idx, spots[st.session_state.idx]
step = 50 if idx == "NIFTY" else 100
atm = round(sp / step) * step
exp = broker.get_current_expiry(idx)

# SCREEN 1: 4-OTM STRIKES
if st.session_state.tab == "STRIKES":
    l1, l2, l3 = st.columns([1.8, 1.5, 1.3])
    l1.caption(f"🔒 **Lots ({idx}):**")
    nl = l2.number_input("Lots", 1, 100, st.session_state.lots[idx], 1, key=f"l_{idx}", label_visibility="collapsed")
    if nl != st.session_state.lots[idx]: st.session_state.lots[idx] = nl
    l3.caption(f"Qty: **{st.session_state.lots[idx] * MULT[idx]}**")

    ce_col, pe_col = st.columns(2)
    with ce_col:
        st.caption("**🟩 CALL (CE)**")
        for i in range(1, 5):
            st_p = atm + i * step
            ltp = broker.get_option_ltp(idx, sp, st_p, "CE")
            a, b = st.columns([1.6, 1])
            a.caption(f"**{st_p} CE**\n₹{ltp}")
            if b.button("BUY", key=f"ce_{i}", type="primary", use_container_width=True):
                r = broker.place_market_order(idx, exp, st_p, "CE", st.session_state.lots[idx], MULT[idx], ltp)
                r.update({"index": idx, "spot_entry": sp, "best": sp, "sl": round(sp - step*0.5, 1), "tgt": round(sp + step, 1), "tsl": False, "ltp": ltp})
                st.session_state.pos.append(r); st.rerun()

    with pe_col:
        st.caption("**🟥 PUT (PE)**")
        for i in range(1, 5):
            st_p = atm - i * step
            ltp = broker.get_option_ltp(idx, sp, st_p, "PE")
            a, b = st.columns([1.6, 1])
            a.caption(f"**{st_p} PE**\n₹{ltp}")
            if b.button("BUY", key=f"pe_{i}", type="primary", use_container_width=True):
                r = broker.place_market_order(idx, exp, st_p, "PE", st.session_state.lots[idx], MULT[idx], ltp)
                r.update({"index": idx, "spot_entry": sp, "best": sp, "sl": round(sp + step*0.5, 1), "tgt": round(sp - step, 1), "tsl": False, "ltp": ltp})
                st.session_state.pos.append(r); st.rerun()

    if st.session_state.pos:
        lat = st.session_state.pos[-1]
        pnl = round((lat["ltp"] - lat["entry_price"]) * lat["qty"], 2)
        st.markdown("---")
        e1, e2, e3 = st.columns([2.2, 1, 1.2])
        e1.caption(f"**{lat['symbol']}**\n{'🟢' if pnl>=0 else '🔴'} **₹{pnl}**")
        if e2.button("EXIT", key="s1_ex", use_container_width=True):
            broker.exit_market_order(lat["order_id"], lat["symbol"], lat["qty"], lat["ltp"])
            st.session_state.hist.append({**lat, "exit_price": lat["ltp"], "pnl": pnl, "status": "EXITED"})
            st.session_state.pos.remove(lat); st.rerun()
        if e3.button("EXIT ALL", key="s1_all", type="primary", use_container_width=True):
            for x in list(st.session_state.pos):
                xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"])
                st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"})
            st.session_state.pos.clear(); st.rerun()

# SCREEN 2: SPOT CHART
elif st.session_state.tab == "CHARTS":
    ipos = [p for p in st.session_state.pos if p["index"] == idx]
    lines = []
    if ipos:
        ap = ipos[-1]
        lines = [
            {"price": ap["tgt"], "color": "#0ecb81", "lineWidth": 2, "lineStyle": 2, "axisLabelVisible": True, "title": "TARGET"},
            {"price": ap["spot_entry"], "color": "#00b0ff", "lineWidth": 2, "lineStyle": 0, "axisLabelVisible": True, "title": f"ENTRY: {ap['symbol']}"},
            {"price": ap["sl"], "color": "#f6465d", "lineWidth": 2, "lineStyle": 2, "axisLabelVisible": True, "title": "SL"}
        ]
    opts = {"height": 270, "layout": {"background": {"type": "solid", "color": "#11151c"}, "textColor": "#848e9c"}, "grid": {"vertLines": {"color": "#1e2329"}, "horzLines": {"color": "#1e2329"}}, "timeScale": {"timeVisible": True}}
    renderLightweightCharts([{"chart": opts, "series": [{"type": "Candlestick", "data": st.session_state.candles[idx], "priceLines": lines}]}], key=f"ch_{idx}")
    if ipos:
        ap = ipos[-1]
        pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
        s1, s2 = st.columns(2)
        ap["sl"] = s1.number_input("SL (Spot)", value=float(ap["sl"]), step=5.0, key="csl")
        ap["tgt"] = s2.number_input("Target (Spot)", value=float(ap["tgt"]), step=5.0, key="ctgt")
        b1, b2, b3 = st.columns([2, 1.5, 1])
        b1.caption(f"**{ap['symbol']}**\n**₹{pnl}**")
        ap["tsl"] = b2.toggle("Trailing SL", value=ap["tsl"], key="ctsl")
        if b3.button("Exit ✖", key="cex", type="primary", use_container_width=True):
            broker.exit_market_order(ap["order_id"], ap["symbol"], ap["qty"], ap["ltp"])
            st.session_state.hist.append({**ap, "exit_price": ap["ltp"], "pnl": pnl, "status": "EXITED"})
            st.session_state.pos.remove(ap); st.rerun()
    else:
        st.caption(f"{idx} मध्ये कोणतीही पोझिशन चालू नाही.")

# SCREEN 3: ORDERS
elif st.session_state.tab == "ORDERS":
    if st.session_state.pos:
        if st.button("🚨 EXIT ALL POSITIONS (Market)", type="primary", use_container_width=True):
            for x in list(st.session_state.pos):
                xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"])
                st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"})
            st.session_state.pos.clear(); st.rerun()
        for x in list(st.session_state.pos):
