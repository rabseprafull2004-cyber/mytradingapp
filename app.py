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

st.markdown("""<style>
.stApp, [data-testid="stAppViewContainer"] {
    background-color: #0b0e11 !important;
    color: #f0f6fc !important;
}
.block-container {
    padding-top: 0.5rem !important;
    padding-bottom: 4.2rem !important;
    max-width: 390px !important;
    margin: auto !important;
}
header[data-testid="stHeader"], footer, #MainMenu, [data-testid="stStatusWidget"] {
    visibility: hidden;
    height: 0%;
}
div[data-testid="stVerticalBlock"] > div { gap: 0.32rem; }

/* Cards - Screenshot सारखे गडद कार्ड */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #151a22 !important;
    border: 1px solid #232a35 !important;
    border-radius: 10px !important;
    padding: 0.38rem 0.5rem !important;
    color: #f0f6fc !important;
}

/* सगळा मजकूर स्पष्ट दिसण्यासाठी */
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] span,
[data-testid="stMarkdownContainer"] div,
[data-testid="stMarkdownContainer"] b {
    color: #f0f6fc !important;
}

/* Primary Green Button (BUY CE / Active NIFTY / Active Nav) */
button[kind="primary"] {
    background-color: #1ed760 !important;
    border: 1px solid #1ed760 !important;
    color: #041d15 !important;
    font-weight: 800 !important;
    border-radius: 6px !important;
    min-height: 28px !important;
    font-size: 0.72rem !important;
    padding: 0.15rem 0.45rem !important;
}
button[kind="primary"] p, button[kind="primary"] div, button[kind="primary"] span {
    color: #041d15 !important;
}

/* Secondary Dark Button */
button[kind="secondary"] {
    background-color: #1c2128 !important;
    border: 1px solid #30363d !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    border-radius: 6px !important;
    min-height: 28px !important;
    font-size: 0.72rem !important;
    padding: 0.15rem 0.45rem !important;
}
button[kind="secondary"] p, button[kind="secondary"] div, button[kind="secondary"] span {
    color: #ffffff !important;
}

/* Red Buttons (PE BUY, EXIT, EXIT ALL, EXIT ALL POSITIONS) */
div[data-testid="stVerticalBlockBorderWrapper"] button[kind="secondary"] {
    background-color: #f6465d !important;
    border-color: #f6465d !important;
    color: #ffffff !important;
    font-weight: 800 !important;
}

/* PE BUY बटन लाल करण्यासाठी */
button[kind="secondary"][data-testid*="pe"],
.strike-pe button {
    background-color: #f6465d !important;
}

/* Input & Selectbox */
input[type="text"] {
    background-color: #0d1117 !important;
    color: #f0f6fc !important;
    border: 1px solid #30363d !important;
}
div[data-baseweb="select"] > div {
    background-color: #1c2128 !important;
    border: 1px solid #30363d !important;
    color: #f0f6fc !important;
    font-size: 0.66rem !important;
    min-height: 26px !important;
}

/* Bottom Navigation Bar - नेहमी खाली फिक्स */
div[data-testid="stHorizontalBlock"]:last-of-type {
    position: fixed;
    bottom: 0;
    left: 0;
    right: 0;
    max-width: 390px;
    margin: auto;
    background: #0d1117;
    padding: 6px 8px 8px 8px;
    border-top: 1px solid #21262d;
    z-index: 9999;
}
</style>""", unsafe_allow_html=True)

APP_ID = st.secrets.get("FYERS_APP_ID", "").strip()
SECRET_ID = st.secrets.get("FYERS_SECRET_ID", "").strip()

DEFAULTS = {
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
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)

# ---------------- FYERS LOGIN (आधीसारखंच) ----------------
if not st.session_state.fy_token:
    with st.expander("🔌 Connect FYERS API", expanded=False):
        if APP_ID and SECRET_ID:
            session = fyersModel.SessionModel(
                client_id=APP_ID,
                secret_key=SECRET_ID,
                redirect_uri="https://google.com",
                response_type="code",
                grant_type="authorization_code",
            )
            st.markdown(f"👉 **[1. Login with FYERS]({session.generate_authcode()})**")
            r_url = st.text_input("2. Login नंतर Address Bar मधील पूर्ण URL पेस्ट करा").strip()
            if st.button("✅ Connect FYERS", type="primary", use_container_width=True):
                codes = parse_qs(urlparse(r_url).query).get("auth_code", [])
                if codes:
                    session.set_token(codes[0])
                    resp = session.generate_token()
                    if resp.get("access_token"):
                        st.session_state.fy_token = resp["access_token"]
                        st.session_state.fy_client_id = APP_ID
                        st.rerun()
                    else:
                        st.error(f"Token error: {resp}")
                else:
                    st.error("auth_code सापडला नाही.")
        else:
            st.warning("Secrets मध्ये FYERS_APP_ID / FYERS_SECRET_ID सेट कर.")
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

# ---------------- HEADER (फोटोप्रमाणे) ----------------
h1, h2 = st.columns([2.2, 1.2])
h1.markdown(
    f"<div style='font-size:1.25rem;font-weight:800;line-height:1.1;color:#f0f6fc;'>{st.session_state.tab}</div>"
    f"<div style='font-size:0.68rem;color:#8b949e;margin-top:2px;'>Current Expiry: {expiry}</div>",
    unsafe_allow_html=True
)
st.session_state.mode = h2.selectbox(
    "Mode",
    ["PAPER", "REAL"],
    index=0 if st.session_state.mode == "PAPER" else 1,
    label_visibility="collapsed",
)
broker.set_mode(st.session_state.mode)


def close_trade(p, status="EXITED"):
    xp = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
    res = broker.exit_market_order(
        p["order_id"], p["symbol"], p["qty"], p["ltp"], fyers_sym=p.get("fyers_sym", "")
    )
    if res.get("status") == "FAILED":
        st.toast(f"Exit failed: {res.get('message', '')}", icon="⚠️")
        return False
    st.session_state.hist.append({**p, "exit_price": p["ltp"], "pnl": xp, "status": status})
    return True


@st.fragment(run_every="2s")
def live_trading_panel():
    if broker.is_connected():
        try:
            st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)
        except Exception:
            pass

    spot = st.session_state.spots[idx]
    ns, ss = st.session_state.spots["NIFTY"], st.session_state.spots["SENSEX"]

    # Index switcher
    with st.container(border=True):
        i1, i2 = st.columns([1.1, 1])
        if i1.button(
            f"🟢 NIFTY {ns:,.2f}",
            use_container_width=True,
            type="primary" if idx == "NIFTY" else "secondary",
        ):
            st.session_state.idx = "NIFTY"
            st.rerun()
        if i2.button(
            f"SENSEX {ss:,.2f}",
            use_container_width=True,
            type="primary" if idx == "SENSEX" else "secondary",
        ):
            st.session_state.idx = "SENSEX"
            st.rerun()

    step, lot_size = (50, 65) if idx == "NIFTY" else (100, 20)
    atm = round(spot / step) * step
    ce_strikes = [int(atm + s * step) for s in range(1, 5)]
    pe_strikes = [int(atm - s * step) for s in range(1, 5)]
    pairs = (
        [(s, "CE") for s in ce_strikes]
        + [(s, "PE") for s in pe_strikes]
        + [(p["strike"], p["opt_type"]) for p in st.session_state.pos if p["index"] == idx]
    )

    ltp_map = {}
    if broker.is_connected():
        try:
            ltp_map = broker.get_bulk_option_ltps(idx, spot, pairs)
        except Exception:
            pass
    for i, (s, t) in enumerate(pairs):
        ltp_map.setdefault((s, t), round(max(15.0, 120.0 - (i % 4) * 18.0), 2))

    for p in list(st.session_state.pos):
        if p["index"] == idx:
            p["ltp"] = ltp_map.get((p["strike"], p["opt_type"]), p["ltp"])
        cs = st.session_state.spots[p["index"]]

        if p.get("tsl") and p.get("sl") is not None:
            sv = 20.0 if p["index"] == "NIFTY" else 50.0
            if p["opt_type"] == "CE" and (cs - sv) > p["sl"]:
                p["sl"] = round(cs - sv, 1)
            elif p["opt_type"] == "PE" and (cs + sv) < p["sl"]:
                p["sl"] = round(cs + sv, 1)

        hit = None
        if p.get("sl") is not None:
            if (p["opt_type"] == "CE" and cs <= p["sl"]) or (p["opt_type"] == "PE" and cs >= p["sl"]):
                hit = "SL HIT"
        if hit is None and p.get("tgt") is not None:
            if (p["opt_type"] == "CE" and cs >= p["tgt"]) or (p["opt_type"] == "PE" and cs <= p["tgt"]):
                hit = "TARGET HIT"
        if hit and close_trade(p, hit):
            st.session_state.pos.remove(p)

    if st.session_state.tab == "4-OTM":
        # Lots Bar
        with st.container(border=True):
            l1, l2, l3, l4, l5 = st.columns([2.2, 0.55, 0.45, 0.55, 1.15])
            l1.markdown("<div style='font-size:0.75rem;font-weight:700;padding-top:4px;'>🔒 Lots (NIFTY):</div>", unsafe_allow_html=True)
            if l2.button("−", key="dec_lot", use_container_width=True) and st.session_state.lots > 1:
                st.session_state.lots -= 1
                st.rerun(scope="fragment")
            l3.markdown(f"<div style='text-align:center;font-weight:800;padding-top:4px;'>{st.session_state.lots}</div>", unsafe_allow_html=True)
            if l4.button("+", key="inc_lot", use_container_width=True):
                st.session_state.lots += 1
                st.rerun(scope="fragment")
            l5.markdown(f"<div style='font-size:0.72rem;padding-top:4px;'>Qty: <b>{st.session_state.lots * lot_size}</b></div>", unsafe_allow_html=True)

        # CE आणि PE Grid
        col_ce, col_pe = st.columns(2)
        for col, title, strikes, otype, btype in [
            (col_ce, "🟩 <b>CALL (CE)</b>", ce_strikes, "CE", "primary"),
            (col_pe, "🟥 <b>PUT (PE)</b>", pe_strikes, "PE", "secondary"),
        ]:
            with col:
                st.markdown(f"<div style='font-size:0.74rem;margin-bottom:2px;'>{title}</div>", unsafe_allow_html=True)
                for s in strikes:
                    ltp = ltp_map[(s, otype)]
                    with st.container(border=True):
                        sc, bc = st.columns([1.45, 0.85])
                        sc.markdown(
                            f"<div style='font-size:0.78rem;font-weight:800;'>{s} {otype}</div>"
                            f"<div style='font-size:0.72rem;color:#c9d1d9;'>₹{ltp:.2f}</div>",
                            unsafe_allow_html=True
                        )
                        if bc.button("BUY", key=f"{otype}_{s}", type=btype, use_container_width=True):
                            res = broker.place_market_order(
                                idx, expiry, s, otype, st.session_state.lots, lot_size, ltp
                            )
                            if res["status"] == "SUCCESS":
                                st.session_state.pos.append({
                                    **res,
                                    "index": idx,
                                    "spot_entry": spot,
                                    "ltp": ltp,
                                    "sl": None,
                                    "tgt": None,
                                    "tsl": False,
                                })
                                st.rerun(scope="fragment")
                            else:
                                st.toast(f"Order failed: {res.get('message')}", icon="❌")

        # Active position bar
        if st.session_state.pos:
            lp = st.session_state.pos[-1]
            pnl = round((lp["ltp"] - lp["entry_price"]) * lp["qty"], 2)
            ptxt = f":green[**● +₹{pnl:,.2f}**]" if pnl >= 0 else f":red[**● -₹{abs(pnl):,.2f}**]"
            with st.container(border=True):
                p1, p2, p3 = st.columns([2.1, 0.8, 1.1])
                p1.markdown(f"<div style='font-size:0.82rem;font-weight:800;'>{lp['symbol']}</div>{ptxt}", unsafe_allow_html=True)
                if p2.button("EXIT", key="q_exit", use_container_width=True):
                    if close_trade(lp, "EXITED"):
                        st.session_state.pos.remove(lp)
                        st.rerun(scope="fragment")
                if p3.button("EXIT ALL", key="q_exit_all", type="secondary", use_container_width=True):
                    for x in list(st.session_state.pos):
                        close_trade(x, "EXIT ALL")
                    st.session_state.pos.clear()
                    st.rerun(scope="fragment")
    else:
        render_charts_and_orders(broker, idx, st.session_state.spots)


live_trading_panel()

# ---------------- BOTTOM NAV (फोटोप्रमाणे 3 टॅब) ----------------
nav1, nav2, nav3 = st.columns(3)
tabs = [
    (nav1, "4-OTM", "📊 4-OTM"),
    (nav2, "CHARTS", "📈 Charts"),
    (nav3, "ORDERS", "📋 Orders"),
]
for col, tab_key, tab_label in tabs:
    if col.button(
        tab_label,
        key=f"nav_{tab_key}",
        use_container_width=True,
        type="primary" if st.session_state.tab == tab_key else "secondary",
    ):
        st.session_state.tab = tab_key
        st.rerun()
