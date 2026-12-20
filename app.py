from urllib.parse import parse_qs, urlparse
import streamlit as st
from fyers_apiv3 import fyersModel
from broker_api import BrokerConnector
from views import render_charts_and_orders

st.set_page_config(
    page_title="4-OTM Scalper Pro",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# इमेजप्रमाणे हुबेहूब डार्क मोड आणि मोबाईल लेआउट CSS
st.markdown("""
<style>
    .stApp {
        background-color: #0b0e11 !important;
        color: #e6edf3 !important;
    }
    .block-container {
        padding-top: 0.7rem !important;
        padding-bottom: 5.5rem !important;
        max-width: 430px !important;
        margin: auto;
    }
    header[data-testid="stHeader"], footer, #MainMenu {
        visibility: hidden;
        height: 0%;
    }
    [data-testid="stStatusWidget"] {
        visibility: hidden;
        height: 0%;
        position: fixed;
    }
    div[data-testid="stVerticalBlock"] > div {
        gap: 0.4rem;
    }

    /* डार्क कार्ड्स आणि बॉर्डर */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #161b22 !important;
        border: 1px solid #262c36 !important;
        border-radius: 12px !important;
        padding: 0.5rem 0.65rem !important;
    }

    /* हिरवे बटण (NIFTY / CE BUY / Active Tab) */
    button[kind="primary"] {
        background-color: #00c087 !important;
        border: 1px solid #00c087 !important;
        color: #041d15 !important;
        font-weight: 800 !important;
        border-radius: 8px !important;
        min-height: 34px !important;
        padding: 0.2rem 0.45rem !important;
        font-size: 0.82rem !important;
    }

    /* डार्क बटण (Secondary) */
    button[kind="secondary"] {
        background-color: #1e242d !important;
        border: 1px solid #30363d !important;
        color: #c9d1d9 !important;
        font-weight: 700 !important;
        border-radius: 8px !important;
        min-height: 34px !important;
        padding: 0.2rem 0.45rem !important;
        font-size: 0.82rem !important;
    }

    /* लाल बटण (PE BUY आणि EXIT ALL) */
    .pe-col button[kind="secondary"],
    .red-btn button[kind="secondary"] {
        background-color: #f6465d !important;
        border: 1px solid #f6465d !important;
        color: #ffffff !important;
        font-weight: 800 !important;
    }

    /* PAPER / REAL ड्रॉपडाउन */
    div[data-baseweb="select"] > div {
        background-color: #1c2128 !important;
        border: 1px solid #30363d !important;
        border-radius: 8px !important;
        color: #e6edf3 !important;
        font-size: 0.78rem !important;
        min-height: 32px !important;
    }

    /* तळाशी फिक्स असलेला नेव्हिगेशन बार */
    .bottom-nav-wrap {
        position: fixed;
        bottom: 0;
        left: 0;
        right: 0;
        background-color: #12161c;
        border-top: 1px solid #262c36;
        padding: 8px 12px 12px 12px;
        z-index: 9999;
        display: flex;
        justify-content: center;
    }
    .bottom-nav-inner {
        width: 100%;
        max-width: 410px;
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

# FYERS API लॉगिन पॅनेल (मूळ लॉजिक)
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
    c1.markdown("<span style='color:#00c087; font-size:0.8rem;'>🟢 <b>FYERS Live Connected</b></span>", unsafe_allow_html=True)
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

# टॉप हेडर (टायटल, एक्सपायरी आणि PAPER/REAL ड्रॉपडाउन)
h1, h2 = st.columns([2.1, 1.3])
with h1:
    st.markdown(f"<div style='font-size:1.35rem; font-weight:800; line-height:1.1;'>{st.session_state.tab}</div>", unsafe_allow_html=True)
    st.markdown(f"<div style='font-size:0.78rem; color:#8b949e; margin-top:2px;'>Current Expiry: {expiry}</div>", unsafe_allow_html=True)
with h2:
    st.session_state.mode = st.selectbox(
        "Mode",
        ["PAPER", "REAL"],
        index=0 if st.session_state.mode == "PAPER" else 1,
        label_visibility="collapsed",
    )

@st.fragment(run_every="2s")
def live_trading_panel():
    # स्पॉट प्राईस अपडेट (मूळ लॉजिक)
    st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)
    spot = st.session_state.spots[idx]
    nifty_spot = st.session_state.spots["NIFTY"]
    sensex_spot = st.session_state.spots["SENSEX"]

    # इंडेक्स टॉगल बार (NIFTY 25,728.55 | SENSEX 83,654.40)
    with st.container(border=True):
        i1, i2 = st.columns(2)
        n_lbl = f"🟢 NIFTY {nifty_spot:,.2f}" if idx == "NIFTY" else f"NIFTY {nifty_spot:,.2f}"
        s_lbl = f"🟢 SENSEX {sensex_spot:,.2f}" if idx == "SENSEX" else f"SENSEX {sensex_spot:,.2f}"
        if i1.button(n_lbl, use_container_width=True, type="primary" if idx == "NIFTY" else "secondary"):
            st.session_state.idx = "NIFTY"
            st.rerun()
        if i2.button(s_lbl, use_container_width=True, type="primary" if idx == "SENSEX" else "secondary"):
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

    ltp_map = broker.get_bulk_option_ltps(idx, spot, needed_pairs)

    # पोझिशन P&L, Trailing SL आणि Auto-Exit तपासणी (मूळ लॉजिक)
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

    # TAB 1: 4-OTM
    if st.session_state.tab == "4-OTM":
        with st.container(border=True):
            l1, l2, l3, l4, l5 = st.columns([2.1, 0.7, 0.5, 0.7, 1.3])
            l1.markdown(f"<div style='padding-top:6px; font-size:0.82rem; color:#c9d1d9;'>🔒 Lots ({idx}):</div>", unsafe_allow_html=True)
            if l2.button("−", key="dec_lot", use_container_width=True):
                if st.session_state.lots > 1:
                    st.session_state.lots -= 1
                    st.rerun(scope="fragment")
            l3.markdown(f"<div style='text-align:center; padding-top:6px; font-weight:800;'>{st.session_state.lots}</div>", unsafe_allow_html=True)
            if l4.button("+", key="inc_lot", use_container_width=True):
                st.session_state.lots += 1
                st.rerun(scope="fragment")
