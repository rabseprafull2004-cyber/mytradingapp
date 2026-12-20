from urllib.parse import parse_qs, urlparse
import streamlit as st
from fyers_apiv3 import fyersModel
from broker_api import BrokerConnector
from views import render_charts_and_orders

st.set_page_config(page_title="4-OTM Scalper Pro", layout="centered", initial_sidebar_state="collapsed")

st.markdown("""
<style>
.stApp, [data-testid="stAppViewContainer"] { background-color: #0b0e11 !important; color: #f0f6fc !important; }
.block-container { padding-top: 0.7rem !important; padding-bottom: 5rem !important; max-width: 420px !important; margin: auto; }
header[data-testid="stHeader"], footer, #MainMenu, [data-testid="stStatusWidget"] { visibility: hidden; height: 0%; }
div[data-testid="stVerticalBlock"] > div { gap: 0.4rem; }
details[data-testid="stExpander"], details[data-testid="stExpander"] summary { background-color: #161b22 !important; color: #f0f6fc !important; border-radius: 10px !important; }
input[type="text"] { background-color: #0d1117 !important; color: #f0f6fc !important; border: 1px solid #30363d !important; }
div[data-testid="stVerticalBlockBorderWrapper"] { background-color: #161b22 !important; border: 1px solid #262c36 !important; border-radius: 10px !important; padding: 0.45rem 0.6rem !important; }
button[kind="primary"] { background-color: #00c087 !important; border: 1px solid #00c087 !important; color: #041d15 !important; font-weight: 800 !important; border-radius: 7px !important; min-height: 32px !important; font-size: 0.78rem !important; }
button[kind="secondary"] { background-color: #1f242d !important; border: 1px solid #30363d !important; color: #c9d1d9 !important; font-weight: 700 !important; border-radius: 7px !important; min-height: 32px !important; font-size: 0.78rem !important; }
div[data-testid="stHorizontalBlock"] > div:nth-child(2) button[kind="secondary"],
div[data-testid="stHorizontalBlock"] > div:nth-child(3) button[kind="secondary"] { background-color: #f6465d !important; border-color: #f6465d !important; color: #ffffff !important; font-weight: 800 !important; }
div[data-baseweb="select"] > div { background-color: #1c2128 !important; border: 1px solid #30363d !important; color: #e6edf3 !important; font-size: 0.75rem !important; }
</style>
""", unsafe_allow_html=True)

APP_ID = st.secrets.get("FYERS_APP_ID", "").strip()
SECRET_ID = st.secrets.get("FYERS_SECRET_ID", "").strip()
REDIRECT_URI = "https://google.com"

for k, v in {"fy_token": None, "fy_client_id": APP_ID, "mode": "PAPER", "idx": "NIFTY", "tab": "4-OTM", "lots": 1, "spots": {"NIFTY": 25728.55, "SENSEX": 83654.40}, "pos": [], "hist": []}.items():
    st.session_state.setdefault(k, v)

if not st.session_state.fy_token:
    with st.expander("🔌 Connect FYERS API", expanded=True):
        if APP_ID and SECRET_ID:
            session = fyersModel.SessionModel(client_id=APP_ID, secret_key=SECRET_ID, redirect_uri=REDIRECT_URI, response_type="code", grant_type="authorization_code")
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

broker = BrokerConnector(mode=st.session_state.mode, client_id=st.session_state.fy_client_id, access_token=st.session_state.fy_token)
idx = st.session_state.idx
expiry = broker.get_current_expiry(idx)

h1, h2 = st.columns([2.1, 1.3])
h1.markdown(f"### {st.session_state.tab}")
h1.caption(f"Current Expiry: **{expiry}**")
st.session_state.mode = h2.selectbox("Mode", ["PAPER", "REAL"], index=0 if st.session_state.mode == "PAPER" else 1, label_visibility="collapsed")

def handle_buy(opt_type, strike, ltp, spot, lot_size):
    res = broker.place_market_order(idx, expiry, strike, opt_type, st.session_state.lots, lot_size, ltp)
    if res["status"] == "SUCCESS":
        st.session_state.pos.append({**res, "index": idx, "spot_entry": spot, "ltp": ltp, "sl": None, "tgt": None, "tsl": False})
        st.rerun(scope="fragment")
    else:
        st.error(res.get("message", "Order Failed"))

def exit_pos(p, status="EXITED"):
    xp = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
    broker.exit_market_order(p["order_id"], p["symbol"], p["qty"], p["ltp"], fyers_sym=p.get("fyers_sym", ""))
    st.session_state.hist.append({**p, "exit_price": p["ltp"], "pnl": xp, "status": status})

@st.fragment(run_every="2s")
def live_trading_panel():
    if broker.is_connected():
        st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)
    spot = st.session_state.spots[idx]
    ns, ss = st.session_state.spots["NIFTY"], st.session_state.spots["SENSEX"]

    with st.container(border=True):
        i1, i2 = st.columns(2)
        if i1.button(f"🟢 NIFTY {ns:,.2f}" if idx == "NIFTY" else f"NIFTY {ns:,.2f}", use_container_width=True, type="primary" if idx == "NIFTY" else "secondary"):
            st.session_state.idx = "NIFTY"
            st.rerun()
        if i2.button(f"🟢 SENSEX {ss:,.2f}" if idx == "SENSEX" else f"SENSEX {ss:,.2f}", use_container_width=True, type="primary" if idx == "SENSEX" else "secondary"):
            st.session_state.idx = "SENSEX"
            st.rerun()

    step_strike = 50 if idx == "NIFTY" else 100
    lot_size = 65 if idx == "NIFTY" else 20
    atm = round(spot / step_strike) * step_strike

    ce_strikes = [int(atm + s * step_strike) for s in range(1, 5)]
    pe_strikes = [int(atm - s * step_strike) for s in range(1, 5)]
    needed_pairs = [(s, "CE") for s in ce_strikes] + [(s, "PE") for s in pe_strikes]
    for p in st.session_state.pos:
        if p["index"] == idx:
            needed_pairs.append((p["strike"], p["opt_type"]))

    if broker.is_connected():
        ltp_map = broker.get_bulk_option_ltps(idx, spot, needed_pairs)
    else:
        ltp_map = {(s, t): round(max(15.0, 120.0 - (i % 4) * 18.0), 2) for i, (s, t) in enumerate(needed_pairs)}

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
            exit_pos(p, hr)
            st.session_state.pos.remove(p)

    if st.session_state.tab == "4-OTM":
        with st.container(border=True):
            l1, l2, l3, l4, l5 = st.columns([2.2, 0.65, 0.5, 0.65, 1.3])
            l1.markdown(f"🔒 **Lots ({idx}):**")
            if l2.button("−", key="dec_lot", use_container_width=True) and st.session_state.lots > 1:
                st.session_state.lots -= 1
                st.rerun(scope="fragment")
            l3.markdown(f"**{st.session_state.lots}**")
            if l4.button("+", key="inc_lot", use_container_width=True):
                st.session_state.lots += 1
                st.rerun(scope="fragment")
            l5.markdown(f"Qty: **{st.session_state.lots * lot_size}**")

        col_ce, col_pe = st.columns(2)
        with col_ce:
            st.markdown("🟩 **CALL (CE)**")
            for strike in ce_strikes:
                ltp = ltp_map[(strike, "CE")]
                with st.container(border=True):
                    s_col, b_col = st.columns([1.35, 1])
                    s_col.markdown(f"**{strike} CE**  \n₹{ltp:.2f}")
                    if b_col.button("BUY", key=f"ce_{strike}", type="primary", use_container_width=True):
                        handle_buy("CE", strike, ltp, spot, lot_size)

        with col_pe:
            st.markdown("🟥 **PUT (PE)**")
            for strike in pe_strikes:
                ltp = ltp_map[(strike, "PE")]
                with st.container(border=True):
                    s_col, b_col = st.columns([1.35, 1])
                    s_col.markdown(f"**{strike} PE**  \n₹{ltp:.2f}")
                    if b_col.button("BUY", key=f"pe_{strike}", type="secondary", use_container_width=True):
                        handle_buy("PE", strike, ltp, spot, lot_size)

        if st.session_state.pos:
            lp = st.session_state.pos[-1]
            pnl = round((lp["ltp"] - lp["entry_price"]) * lp["qty"], 2)
            pnl_txt = f":green[**● +₹{pnl:,.2f}**]" if pnl >= 0 else f":red[**● -₹{abs(pnl):,.2f}**]"
            with st.container(border=True):
