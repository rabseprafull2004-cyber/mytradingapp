import base64
import hashlib
from urllib.parse import parse_qs, urlparse
from broker_api import BrokerConnector
import pyotp
import requests
import streamlit as st
from streamlit_autorefresh import st_autorefresh
from views import render_charts_and_orders

st.set_page_config(
    page_title="OTM Scalper Pro",
    layout="centered",
    initial_sidebar_state="collapsed",
)

APP_ID = st.secrets.get("FYERS_APP_ID", "").strip()
SECRET_ID = st.secrets.get("FYERS_SECRET_ID", "").strip()
TOTP_KEY = st.secrets.get("FYERS_TOTP_KEY", "").strip().replace(" ", "")
REDIRECT_URI = "https://google.com"

defaults = {
    "fy_token": None,
    "fy_client_id": APP_ID,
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

st_autorefresh(interval=2000, key="live_tick")

def b64(val):
  return base64.b64encode(str(val).encode("ascii")).decode("ascii")

def login_with_id_pin(user_id_or_mobile, pin):
  try:
    s = requests.Session()
    s.headers.update({
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            " (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json",
        "Content-Type": "application/json",
    })

    h_t2 = "https://" + "api-t2" + ".fyers.in/vagator/v2/"
    h_t1 = "https://" + "api-t1" + ".fyers.in/api/v3/"

    u1 = h_t2 + "send_login_otp_v2"
    u2 = h_t2 + "verify_otp"
    u3 = h_t2 + "verify_pin_v2"
    u4 = h_t1 + "token"
    u5 = h_t1 + "validate-authcode"

    # Step 1: Send Mobile / ID
    res1 = s.post(u1, json={"fy_id": b64(user_id_or_mobile), "app_id": "2"})
    if not res1.text:
      return None, f"Step 1 Empty ({res1.status_code})"
    r1 = res1.json()
    if "request_key" not in r1:
      return None, f"ID Error: {r1.get('message', r1)}"

    # Step 2: Verify Auto TOTP
    otp = pyotp.TOTP(TOTP_KEY).now()
    res2 = s.post(u2, json={"request_key": r1["request_key"], "otp": str(otp)})
    r2 = res2.json()
    if "request_key" not in r2:
      return None, f"TOTP Error: {r2.get('message', r2)}"

    # Step 3: Verify 4-Digit PIN
    res3 = s.post(
        u3,
        json={
            "request_key": r2["request_key"],
            "identity_type": "pin",
            "identifier": b64(pin),
        },
    )
    r3 = res3.json()
    if "data" not in r3 or "access_token" not in r3["data"]:
      return None, f"PIN Error: {r3.get('message', 'चुकीचा PIN')}"

    # Step 4: Get Auth Code
    app_prefix, app_type = APP_ID.split("-")
    s.headers.update({"authorization": f"Bearer {r3['data']['access_token']}"})
    payload = {
        "fyers_id": user_id_or_mobile,
        "app_id": app_prefix,
        "redirect_uri": REDIRECT_URI,
        "appType": app_type,
        "code_challenge": "",
        "state": "sample",
        "scope": "",
        "nonce": "",
        "response_type": "code",
        "create_cookie": True,
    }
    res4 = s.post(u4, json=payload)
    r4 = res4.json()
    if "Url" not in r4:
      return None, f"Token URL Error: {r4.get('message', r4)}"

    auth_code = parse_qs(urlparse(r4["Url"]).query)["auth_code"][0]

    # Step 5: Generate Final Access Token
    app_hash = hashlib.sha256(f"{APP_ID}:{SECRET_ID}".encode()).hexdigest()
    res5 = requests.post(
        u5,
        json={
            "grant_type": "authorization_code",
            "appIdHash": app_hash,
            "code": auth_code,
        },
    )
    r5 = res5.json()

    if r5.get("access_token"):
      st.session_state.fy_client_id = APP_ID
      return r5["access_token"], None
    return None, f"Final Token Error: {r5.get('message', r5)}"
  except Exception as e:
    return None, str(e)

# --- LOGIN PANEL (रिकामे रकाने - तू स्वतः टाकून लॉगिन कर) ---
if not st.session_state.fy_token:
  with st.expander("🔌 Connect FYERS (ID & PIN Login)", expanded=True):
    uid_input = st.text_input(
        "FYERS Mobile No. किंवा Client ID", value=""
    ).strip()
    pin_input = st.text_input(
        "४-अंकी FYERS PIN", value="", type="password", max_chars=4
    ).strip()

    if st.button("✅ Login FYERS", type="primary", use_container_width=True):
      if uid_input and len(pin_input) == 4 and pin_input.isdigit():
        with st.spinner("FYERS कनेक्ट होत आहे..."):
          token, err = login_with_id_pin(uid_input, pin_input)
          if token:
            st.session_state.fy_token = token
            st.success("FYERS Connected!")
            st.rerun()
          else:
            st.error(err)
      else:
        st.warning("कृपया मोबाईल नंबर/ID आणि ४-अंकी PIN टाका.")
else:
  c_top1, c_top2 = st.columns([3, 1])
  c_top1.success("🟢 FYERS Live Connected")
  if c_top2.button("Logout", use_container_width=True):
    st.session_state.fy_token = None
    st.rerun()

broker = BrokerConnector(
    mode=st.session_state.mode,
    client_id=st.session_state.fy_client_id,
    access_token=st.session_state.fy_token,
)
st.session_state.spots = broker.get_next_spot_prices(st.session_state.spots)

for p in list(st.session_state.pos):
  p["ltp"] = broker.get_option_ltp(
      p["index"], st.session_state.spots[p["index"]], p["strike"], p["opt_type"]
  )
  cur_spot = st.session_state.spots[p["index"]]
  if p.get("tsl") and p.get("sl") is not None:
    step = 20.0 if p["index"] == "NIFTY" else 50.0
    if p["opt_type"] == "CE" and (cur_spot - step) > p["sl"]:
      p["sl"] = round(cur_spot - step, 1)
    elif p["opt_type"] == "PE" and (cur_spot + step) < p["sl"]:
      p["sl"] = round(cur_spot + step, 1)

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
