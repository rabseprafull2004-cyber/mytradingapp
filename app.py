from urllib.parse import parse_qs, urlparse
import streamlit as st
import streamlit.components.v1 as components
from fyers_apiv3 import fyersModel
from broker_api import BrokerConnector
from views import build_ui_html

st.set_page_config(
    page_title="4-OTM Scalper Pro",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown("""<style>
header[data-testid="stHeader"], footer, #MainMenu, [data-testid="stStatusWidget"] { visibility: hidden; height: 0%; }
.block-container { padding: 0 !important; max-width: 430px !important; margin: auto !important; }
iframe { border: none !important; }
body { background: #0b0e11; }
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

# Handle UI button clicks
ui_val = components.html("", height=0)
if isinstance(st.session_state.get("ui_event"), dict):
    pass

broker = BrokerConnector(
    mode=st.session_state.mode,
    client_id=st.session_state.fy_client_id,
    access_token=st.session_state.fy_token,
)
idx = st.session_state.idx
expiry = broker.get_current_expiry(idx)

html = build_ui_html(broker, idx, st.session_state.spots, expiry)
components.html(html, height=790, scrolling=False)
