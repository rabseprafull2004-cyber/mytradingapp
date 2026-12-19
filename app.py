import streamlit as st
import time
from streamlit_autorefresh import st_autorefresh
from broker_api import BrokerConnector
from views import render_charts_and_orders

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
    c["close"] = spots[k]; c["high"] = max(c["high"], spots[k]); c["low"] = min(c["low"], spots[k])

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
else:
    render_charts_and_orders(broker, idx, spots)

st.markdown("---")
n1, n2, n3 = st.columns(3)
if n1.button("📊 4-OTM", use_container_width=True, type="primary" if st.session_state.tab=="STRIKES" else "secondary"):
    st.session_state.tab = "STRIKES"; st.rerun()
if n2.button("📈 Charts", use_container_width=True, type="primary" if st.session_state.tab=="CHARTS" else "secondary"):
    st.session_state.tab = "CHARTS"; st.rerun()
if n3.button(f"🧾 Orders ({len(st.session_state.pos)})", use_container_width=True, type="primary" if st.session_state.tab=="ORDERS" else "secondary"):
    st.session_state.tab = "ORDERS"; st.rerun()
