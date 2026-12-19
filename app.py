from urllib.parse import parse_qs, urlparse
from broker_api import BrokerConnector
from charts_orders import render_charts_and_orders
from fyers_apiv3 import fyersModel
import streamlit as st
from streamlit_autorefresh import st_autorefresh

st.set_page_config(
    page_title="OTM Scalper Pro",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# Session State Initialization
defaults = {
    "fy_token": None,
    "fy_client_id": (
        st.secrets.get("FYERS_CLIENT_ID", "")
        if "FYERS_CLIENT_ID" in st.secrets
        else ""
    ),
    "fy_secret": (
        st.secrets.get("FYERS_SECRET_ID", "")
        if "FYERS_SECRET_ID" in st.secrets
        else ""
    ),
    "mode": "PAPER",
    "idx": "NIFTY",
    "tab": "CHARTS",
    "spots": {"NIFTY": 24500.0, "SENSEX": 80500.0},
    "pos": [],
    "hist": [],
}
for k, v in defaults.items():
  if k not in st.session_state:
    st.session_state[k] = v

# Auto-refresh दर २ सेकंदांनी
st_autorefresh(interval=2000, key="live_tick")

# FYERS API LOGIN PANEL
if not st.session_state.fy_token:
  with st.expander("🔌 Connect Fyers API", expanded=True):
    cid = st.text_input(
        "Fyers App ID", value=st.session_state.fy_client_id
    ).strip()
    sec = st.text_input(
        "Fyers Secret ID", type="password", value=st.session_state.fy_secret
    ).strip()

    st.session_state.fy_client_id = cid
    st.session_state.fy_secret = sec

    # खात्री करा की FYERS MyAPI Dashboard मध्ये हीच URL सेव्ह आहे!
    REDIRECT_URI = "https://www.google.com"

    if cid and sec:
      session = fyersModel.SessionModel(
          client_id=cid,
          secret_key=sec,
          redirect_uri=REDIRECT_URI,
          response_type="code",
          grant_type="authorization_code",
      )
      auth_url = session.generate_authcode()
      st.markdown(f"👉 **[1. Login with FYERS]({auth_url})**")
      redirect_resp = st.text_input(
          "2. Login नंतर Address Bar मधील पूर्ण URL येथे पेस्ट कर"
      ).strip()

      if st.button("✅ Connect FYERS", type="primary", use_container_width=True):
        parsed = urlparse(redirect_resp)
        params = parse_qs(parsed.query)
        codes = params.get("auth_code", [])
        if codes:
          try:
            session.set_token(codes[0])
            resp = session.generate_token()
            if resp.get("access_token"):
              st.session_state.fy_token = resp["access_token"]
              st.success("FYERS Connected!")
              st.rerun()
            else:
              st.error(f"FYERS Error: {resp}")
          except Exception as e:
            st.error(f"Login Error: {e}")
        else:
          st.error("URL मध्ये auth_code सापडला नाही. पूर्ण URL पेस्ट कर.")
else:
  c_top1, c_top2 = st.columns([3, 1])
  c_top1.success("🟢 FYERS Live Connected")
  if c_top2.button("Logout", use_container_width=True):
    st.session_state.fy_token = None
    st.rerun()

# Broker Instance & Live Price Update
broker = BrokerConnector(
    mode=st.session_state.mode,
    client_id=st.session_state.fy_client_id,
    access_token=st.session_state.fy_token,
)
st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)

# Update Active Positions LTP & Check SL/Target
for p in list(st.session_state.pos):
  p["ltp"] = broker.get_option_ltp(
      p["index"], st.session_state.spots[p["index"]], p["strike"], p["opt_type"]
  )
  cur_spot = st.session_state.spots[p["index"]]

  # Trailing SL Logic
  if p.get("tsl") and p.get("sl") is not None:
    step = 20.0 if p["index"] == "NIFTY" else 50.0
    if p["opt_type"] == "CE" and (cur_spot - step) > p["sl"]:
      p["sl"] = round(cur_spot - step, 1)
    elif p["opt_type"] == "PE" and (cur_spot + step) < p["sl"]:
      p["sl"] = round(cur_spot + step, 1)

  # Auto SL / Target Hit Check
  hit_reason = None
  if p.get("sl") is not None:
    if (p["opt_type"] == "CE" and cur_spot <= p["sl"]) or (
        p["opt_type"] == "PE" and cur_spot >= p["sl"]
    ):
      hit_reason = "SL HIT"
  if p.get("tgt") is not None and not hit_reason:
    if (p["opt_type"] == "CE" and cur_spot >= p["tgt"]) or (
        p["opt_type"] == "PE" and cur_spot <= p["tgt"]
    ):
      hit_reason = "TARGET HIT"

  if hit_reason:
    xp = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
    broker.exit_market_order(
        p["order_id"],
        p["symbol"],
        p["qty"],
        p["ltp"],
        fyers_sym=p.get("fyers_sym", ""),
    )
    st.session_state.hist.append(
        {**p, "exit_price": p["ltp"], "pnl": xp, "status": hit_reason}
    )
    st.session_state.pos.remove(p)

# Top Controls: Index, Mode & Safety Lock
m1, m2, m3 = st.columns([1.2, 1.2, 1])
st.session_state.idx = m1.selectbox(
    "Index",
    ["NIFTY", "SENSEX"],
    index=0 if st.session_state.idx == "NIFTY" else 1,
    label_visibility="collapsed",
)
st.session_state.mode = m2.selectbox(
    "Mode",
    ["PAPER", "REAL"],
    index=0 if st.session_state.mode == "PAPER" else 1,
    label_visibility="collapsed",
)
real_lock = m3.toggle(
    "🔓 Unlock", value=True if st.session_state.mode == "PAPER" else False
)

idx = st.session_state.idx
spot = st.session_state.spots[idx]
expiry = broker.get_current_expiry(idx)
step_strike = 50 if idx == "NIFTY" else 100
default_lot_qty = 65 if idx == "NIFTY" else 20

st.markdown(f"### {idx}: **{spot:,.2f}** `Exp: {expiry}`")

# One-Tap OTM Scalper Controls
s1, s2 = st.columns(2)
otm_steps = s1.number_input("OTM Steps", min_value=0, max_value=10, value=1)
lots = s2.number_input("Lots", min_value=1, max_value=50, value=1)

atm = round(spot / step_strike) * step_strike
ce_strike = int(atm + (otm_steps * step_strike))
pe_strike = int(atm - (otm_steps * step_strike))

ce_ltp = broker.get_option_ltp(idx, spot, ce_strike, "CE")
pe_ltp = broker.get_option_ltp(idx, spot, pe_strike, "PE")

b_ce, b_pe = st.columns(2)
can_trade = (st.session_state.mode == "PAPER") or (
    st.session_state.mode == "REAL" and real_lock and st.session_state.fy_token
)

if b_ce.button(
    f"🟢 BUY {ce_strike} CE @ ₹{ce_ltp}",
    use_container_width=True,
    disabled=not can_trade,
):
  res = broker.place_market_order(
      idx, expiry, ce_strike, "CE", lots, default_lot_qty, ce_ltp
  )
  if res["status"] == "SUCCESS":
    st.session_state.pos.append({
        **res,
        "index": idx,
        "spot_entry": spot,
        "ltp": ce_ltp,
        "sl": None,
        "tgt": None,
        "tsl": False,
    })
    st.rerun()
  else:
    st.error(res.get("message", "Order Failed"))

if b_pe.button(
    f"🔴 BUY {pe_strike} PE @ ₹{pe_ltp}",
    use_container_width=True,
    disabled=not can_trade,
):
  res = broker.place_market_order(
      idx, expiry, pe_strike, "PE", lots, default_lot_qty, pe_ltp
  )
  if res["status"] == "SUCCESS":
    st.session_state.pos.append({
        **res,
        "index": idx,
        "spot_entry": spot,
        "ltp": pe_ltp,
        "sl": None,
        "tgt": None,
        "tsl": False,
    })
    st.rerun()
  else:
    st.error(res.get("message", "Order Failed"))

# Tabs: CHARTS / ORDERS
t1, t2 = st.columns(2)
if t1.button(
    "📈 CHARTS",
    use_container_width=True,
    type="primary" if st.session_state.tab == "CHARTS" else "secondary",
):
  st.session_state.tab = "CHARTS"
  st.rerun()
if t2.button(
    f"📋 ORDERS ({len(st.session_state.pos)})",
    use_container_width=True,
    type="primary" if st.session_state.tab == "ORDERS" else "secondary",
):
  st.session_state.tab = "ORDERS"
  st.rerun()

render_charts_and_orders(broker, idx, st.session_state.spots)
