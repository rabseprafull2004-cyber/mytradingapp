from urllib.parse import parse_qs, urlparse
from fyers_apiv3 import fyersModel
import streamlit as st

# Session State Initialize (जर आधी केले नसेल तर)
if "fy_token" not in st.session_state:
  st.session_state.fy_token = None
if "fy_client_id" not in st.session_state:
  st.session_state.fy_client_id = ""
if "fy_secret" not in st.session_state:
  st.session_state.fy_secret = ""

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

    # खात्री करा की हीच URL तुमच्या Fyers MyAPI डॅशबोर्डमध्ये आहे
    REDIRECT_URI = "https://127.0.0.1:8080/login"

    if cid and sec:
      try:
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

        if st.button("✅ Connect FYERS", type="primary"):
          if not redirect_resp:
            st.warning("कृपया आधी URL पेस्ट करा.")
          else:
            # URL मधून auth_code काढणे (किंवा थेट कोड पेस्ट केला असल्यास तो घेणे)
            if "auth_code=" in redirect_resp:
              parsed = urlparse(redirect_resp)
              params = parse_qs(parsed.query)
              auth_code = params.get("auth_code", [None])[0]
            else:
              auth_code = redirect_resp

            if auth_code:
              session.set_token(auth_code)
              resp = session.generate_token()

              if resp.get("access_token"):
                st.session_state.fy_token = resp["access_token"]
                st.success("✅ FYERS Connected!")
                st.rerun()
              else:
                st.error(f"❌ FYERS Error: {resp.get('message', resp)}")
            else:
              st.error("❌ URL मध्ये 'auth_code' सापडला नाही. पूर्ण लिंक तपासा.")
      except Exception as e:
        st.error(f"⚠️ Setup Error: {e}")
