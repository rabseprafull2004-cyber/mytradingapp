from urllib.parse import parse_qs, urlparse
from broker_api import BrokerConnector
from fyers_apiv3 import fyersModel
import streamlit as st
from views import render_charts_and_orders

st.set_page_config(
    page_title="4-OTM Scalper Pro",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    .block-container { padding-top: 0.7rem; padding-bottom: 1rem; max-width: 460px; }
    div[data-testid="stVerticalBlock"] > div { gap: 0.35rem; }
    [data-testid="stStatusWidget"] { visibility: hidden; height: 0%; position: fixed; }
    button[kind="primary"] {
        background-color: #00c087 !important;
        border-color: #00c087 !important;
        color: #000000 !important;
        font-weight: 700 !important;
    }
    div[data-testid="column"]:nth-of-type(2) button[kind="secondary"] {
        background-color: #e5484d !important;
        border-color: #e5484d !important;
        color: #ffffff !important;
        font-weight: 700 !important;
    }
</style>
""", unsafe_allow_html=True)

APP_ID = st.secrets.get("FYERS_APP_ID", "").strip()
SECRET_ID = st.secrets.get("FYERS_SECRET_ID", "").strip()
REDIRECT_URI = "https://google.com"

defaults = {
    "fy_token": None,
    "fy_client_id": APP_ID,
    "mode": "PAPER",
    "idx": "NIFTY",
    "tab": "4-OTM",
    "lots": 1,
    "spots": {"NIFTY": 25728.55, "SENSEX": 83654.40},
    "pos": [],
    "hist": [],
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v

if not st.session_state.fy_token:
    with st.expander("🔌 Connect FYERS API", expanded=True):
        if APP_ID and SECRET_ID:
            session = fyersModel.SessionModel(
                client_id=APP_ID,
                secret_key=SECRET_ID,
                redirect_uri=REDIRECT_URI,
                response_type="code",
                grant_type="authorization_code",
            )
            st.markdown(f"👉 **[1. Login with FYERS]({session.generate_authcode()})**")
            r_url = st.text_input("2. Login नंतर Google च्या Address Bar मधील पूर्ण URL येथे पेस्ट कर").strip()
            if st.button("✅ Connect FYERS", type="primary", use_container_width=True):
                codes = parse_qs(urlparse(r_url).query).get("auth_code", [])
                if codes:
                    try:
                        session.set_token(codes[0])
                        resp = session.generate_token()
                        if resp.get("access_token"):
                            st.session_state.fy_token = resp["access_token"]
                            st.session_state.fy_client_id = APP_ID
                            st.rerun()
                        else:
                            st.error(f"FYERS Error: {resp}")
                    except Exception as e:
                        st.error(f"Login Error: {e}")
                else:
                    st.error("URL मध्ये auth_code सापडला नाही.")
        else:
            st.error("Secrets मध्ये FYERS_APP_ID आणि FYERS_SECRET_ID तपासा.")
else:
    c1, c2 = st.columns([3, 1])
    c1.caption("🟢 **FYERS Live Connected**")
    if c2.button("Logout", use_container_width=True):
        st.session_state.fy_token = None
        st.rerun()

broker = BrokerConnector(
    mode=st.session_state.mode,
    client_id=st.session_state.fy_client_id,
    access_token=st.session_state.fy_token,
)

idx = st.session_state.idx
expiry = broker.get_current_expiry(idx)

h1, h2 = st.columns([2, 1.3])
h1.markdown(f"### {st.session_state.tab}")
h1.caption(f"Current Expiry: **{expiry}**")
st.session_state.mode = h2.selectbox(
    "Mode",
    ["PAPER", "REAL"],
    index=0 if st.session_state.mode == "PAPER" else 1,
    label_visibility="collapsed",
)

i1, i2 = st.columns(2)
if i1.button("🟢 NIFTY", use_container_width=True, type="primary" if idx == "NIFTY" else "secondary"):
    st.session_state.idx = "NIFTY"
    st.rerun()
if i2.button("SENSEX", use_container_width=True, type="primary" if idx == "SENSEX" else "secondary"):
    st.session_state.idx = "SENSEX"
    st.rerun()

@st.fragment(run_every="2s")
def live_trading_panel():
    st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)
    spot = st.session_state.spots[idx]
    step_strike = 50 if idx == "NIFTY" else 100
    lot_size = 65 if idx == "NIFTY" else 20
    atm = round(spot / step_strike) * step_strike

    ce_strikes = [int(atm + s * step_strike) for s in range(1, 5)]
    pe_strikes = [int(atm - s * step_strike) for s in range(1, 5)]
    needed_pairs = [(s, "CE") for s in ce_strikes] + [(s, "PE") for s in pe_strikes]
    for p in st.session_state.pos:
        if p["index"] == idx:
            needed_pairs.append((p["strike"], p["opt_type"]))

    ltp_map = broker.get_bulk_option_ltps(idx, spot, needed_pairs)

    for p in list(st.session_state.pos):
        if p["index"] == idx:
            p["ltp"] = ltp_map.get((p["strike"], p["opt_type"]), p["ltp"])
        cs = st.session_state.spots[p["index"]]
        if p.get("tsl") and p.get("sl") is not None:
            st_val = 20.0 if p["index"] == "NIFTY" else 50.0
            if p["opt_type"] == "CE" and (cs - st_val) > p["sl"]:
                p["sl"] = round(cs - st_val, 1)
            elif p["opt_type"] == "PE" and (cs + st_val) < p["sl"]:
                p["sl"] = round(cs + st_val, 1)

        hr = None
        if p.get("sl") is not None:
            if (p["opt_type"] == "CE" and cs <= p["sl"]) or (p["opt_type"] == "PE" and cs >= p["sl"]):
                hr = "SL HIT"
        if p.get("tgt") is not None and not hr:
            if (p["opt_type"] == "CE" and cs >= p["tgt"]) or (p["opt_type"] == "PE" and cs <= p["tgt"]):
                hr = "TARGET HIT"

        if hr:
            xp = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
            broker.exit_market_order(p["order_id"], p["symbol"], p["qty"], p["ltp"], fyers_sym=p.get("fyers_sym", ""))
            st.session_state.hist.append({**p, "exit_price": p["ltp"], "pnl": xp, "status": hr})
            st.session_state.pos.remove(p)

    st.markdown(f"#### {idx}: **{spot:,.2f}**")

    if st.session_state.tab == "4-OTM":
        with st.container(border=True):
            l1, l2, l3, l4, l5 = st.columns([2.2, 0.7, 0.7, 0.7, 1.5])
            l1.markdown(f"🔒 **Lots ({idx}):**")
            if l2.button("➖", key="dec_lot", use_container_width=True):
                if st.session_state.lots > 1:
                    st.session_state.lots -= 1
                    st.rerun(scope="fragment")
            l3.markdown(f"**{st.session_state.lots}**")
            if l4.button("➕", key="inc_lot", use_container_width=True):
                st.session_state.lots += 1
                st.rerun(scope="fragment")
            l5.markdown(f"`Qty: {st.session_state.lots * lot_size}`")

        col_ce, col_pe = st.columns(2)
        with col_ce:
            st.markdown("🟢 **CALL (CE)**")
            for strike in ce_strikes:
                ltp = ltp_map[(strike, "CE")]
                with st.container(border=True):
                    s_col, b_col = st.columns([1.4, 1])
                    s_col.markdown(f"**{strike} CE**  \n₹{ltp:.2f}")
                    if b_col.button("BUY", key=f"ce_{strike}", type="primary", use_container_width=True):
                        res = broker.place_market_order(idx, expiry, strike, "CE", st.session_state.lots, lot_size, ltp)
                        if res["status"] == "SUCCESS":
                            st.session_state.pos.append({**res, "index": idx, "spot_entry": spot, "ltp": ltp, "sl": None, "tgt": None, "tsl": False})
                            st.rerun(scope="fragment")

        with col_pe:
            st.markdown("🔴 **PUT (PE)**")
            for strike in pe_strikes:
                ltp = ltp_map[(strike, "PE")]
                with st.container(border=True):
                    s_col, b_col = st.columns([1.4, 1])
                    s_col.markdown(f"**{strike} PE**  \n₹{ltp:.2f}")
                    if b_col.button("BUY", key=f"pe_{strike}", type="secondary", use_container_width=True):
                        res = broker.place_market_order(idx, expiry, strike, "PE", st.session_state.lots, lot_size, ltp)
                        if res["status"] == "SUCCESS":
                            st.session_state.pos.append({**res, "index": idx, "spot_entry": spot, "ltp": ltp, "sl": None, "tgt": None, "tsl": False})
                            st.rerun(scope="fragment")

        if st.session_state.pos:
            lp = st.session_state.pos[-1]
            pnl = round((lp["ltp"] - lp["entry_price"]) * lp["qty"], 2)
            pnl_txt = f":green[**+₹{pnl:,.2f}**]" if pnl >= 0 else f":red[**-₹{abs(pnl):,.2f}**]"
            with st.container(border=True):
                p1, p2, p3 = st.columns([2, 1, 1.2])
                p1.markdown(f"**{lp['symbol']}**  \n{pnl_txt}")
                if p2.button("EXIT", key="q_exit", use_container_width=True):
                    broker.exit_market_order(lp["order_id"], lp["symbol"], lp["qty"], lp["ltp"], fyers_sym=lp.get("fyers_sym", ""))
                    st.session_state.hist.append({**lp, "exit_price": lp["ltp"], "pnl": pnl, "status": "EXITED"})
                    st.session_state.pos.remove(lp)
                    st.rerun(scope="fragment")
                if p3.button("EXIT ALL", key="q_exit_all", type="secondary", use_container_width=True):
                    for x in list(st.session_state.pos):
                        xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                        broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"], fyers_sym=x.get("fyers_sym", ""))
                        st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"})
                    st.session_state.pos.clear()
                    st.rerun(scope="fragment")
    else:
        render_charts_and_orders(broker, idx, st.session_state.spots)

live_trading_panel()

st.divider()
