import base64
import hashlib
from urllib.parse import parse_qs, urlparse
from broker_api import BrokerConnector
import pyotp
import requests
import streamlit as st
from streamlit_autorefresh import st_autorefresh
import streamlit.components.v1 as components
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

JS_LOGIN_HTML = """
<div id="status" style="color:#00b0ff; font-family:sans-serif; font-size:14px;">⏳ मोबाईलवरून FYERS कनेक्ट होत आहे...</div>
<script>
async function runLogin() {
    const stDiv = document.getElementById('status');
    try {
        const u1 = "https://" + "api-t2" + ".fyers.in/vagator/v2/send_login_otp_v2";
        const u2 = "https://" + "api-t2" + ".fyers.in/vagator/v2/verify_otp";
        const u3 = "https://" + "api-t2" + ".fyers.in/vagator/v2/verify_pin_v2";
        const u4 = "https://" + "api-t1" + ".fyers.in/api/v3/token";

        let r1 = await fetch(u1, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({fy_id: "__B64_UID__", app_id: "2"})
        }).then(r => r.json());

        if (!r1.request_key) { stDiv.innerHTML = "❌ ID Error: " + JSON.stringify(r1); return; }

        let r2 = await fetch(u2, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({request_key: r1.request_key, otp: "__OTP__"})
        }).then(r => r.json());

        if (!r2.request_key) { stDiv.innerHTML = "❌ TOTP Error: " + JSON.stringify(r2); return; }

        let r3 = await fetch(u3, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({request_key: r2.request_key, identity_type: "pin", identifier: "__B64_PIN__"})
        }).then(r => r.json());

        if (!r3.data || !r3.data.access_token) { stDiv.innerHTML = "❌ PIN Error: " + JSON.stringify(r3); return; }

        let r4 = await fetch(u4, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'authorization': 'Bearer ' + r3.data.access_token
            },
            body: JSON.stringify({
                fyers_id: "__RAW_UID__",
                app_id: "__APP_PRE__",
                redirect_uri: "__REDIR__",
                appType: "__APP_TYPE__",
                code_challenge: "",
                state: "sample",
                scope: "",
                nonce: "",
                response_type: "code",
                create_cookie: true
            })
        }).then(r => r.json());

        if (r4.Url) {
            const urlObj = new URL(r4.Url);
            const authCode = urlObj.searchParams.get("auth_code");
            stDiv.innerHTML = "✅ यशस्वी! अ‍ॅप जोडले जात आहे...";
            const parentUrl = new URL(window.parent.location.href);
            parentUrl.searchParams.set("acode", authCode);
            window.parent.location.href = parentUrl.toString();
        } else {
            stDiv.innerHTML = "❌ Token Error: " + JSON.stringify(r4);
        }
    } catch (err) {
        stDiv.innerHTML = "❌ Network Error: " + err.message;
    }
}
runLogin();
</script>
"""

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

if not st.session_state.fy_token and "acode" in st.query_params:
    acode = st.query_params["acode"]
    try:
        app_hash = hashlib.sha256(f"{APP_ID}:{SECRET_ID}".encode()).hexdigest()
        u5 = "https://" + "api-t1" + ".fyers.in/api/v3/validate-authcode"
        res5 = requests.post(
            u5,
            json={
                "grant_type": "authorization_code",
                "appIdHash": app_hash,
                "code": acode,
            },
        ).json()
        if res5.get("access_token"):
            st.session_state.fy_token = res5["access_token"]
            st.session_state.fy_client_id = APP_ID
            st.query_params.clear()
            st.rerun()
        else:
            st.error(f"Token Error: {res5}")
            st.query_params.clear()
    except Exception as e:
        st.error(f"Auth Error: {e}")
        st.query_params.clear()

st_autorefresh(interval=2000, key="live_tick")

if not st.session_state.fy_token:
    with st.expander("🔌 Connect FYERS (Mobile / ID & PIN Login)", expanded=True):
        uid_input = st.text_input("FYERS Mobile No. किंवा Client ID", value="").strip()
        pin_input = st.text_input("४-अंकी FYERS PIN", value="", type="password", max_chars=4).strip()

        if st.button("✅ Login FYERS", type="primary", use_container_width=True):
            if uid_input and len(pin_input) == 4 and pin_input.isdigit():
                current_otp = pyotp.TOTP(TOTP_KEY).now()
                app_prefix, app_type = APP_ID.split("-")
                b64_uid = base64.b64encode(uid_input.encode()).decode()
                b64_pin = base64.b64encode(pin_input.encode()).decode()

                html_code = (
                    JS_LOGIN_HTML.replace("__B64_UID__", b64_uid)
                    .replace("__OTP__", str(current_otp))
                    .replace("__B64_PIN__", b64_pin)
                    .replace("__RAW_UID__", uid_input)
                    .replace("__APP_PRE__", app_prefix)
                    .replace("__REDIR__", REDIRECT_URI)
                    .replace("__APP_TYPE__", app_type)
                )
                components.html(html_code, height=60)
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
