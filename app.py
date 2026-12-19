# FYERS API LOGIN PANEL
if not st.session_state.fy_token:
    with st.expander("🔌 Connect Fyers API", expanded=True):
        cid = st.text_input(
            "Fyers App ID",
            value=st.session_state.fy_client_id
        )

        sec = st.text_input(
            "Fyers Secret ID",
            type="password",
            value=st.session_state.fy_secret
        )

        st.session_state.fy_client_id = cid
        st.session_state.fy_secret = sec

        REDIRECT_URI = "https://127.0.0.1:8080/login"

        if cid and sec:
            session = fyersModel.SessionModel(
                client_id=cid,
                secret_key=sec,
                redirect_uri=REDIRECT_URI,
                response_type="code",
                grant_type="authorization_code"
            )

            auth_url = session.generate_authcode()

            st.markdown(
                f"[1. Login with FYERS]({auth_url})"
            )

            redirect_resp = st.text_input(
                "2. Login नंतर Address Bar मधील पूर्ण URL येथे पेस्ट कर"
            )

            if st.button("✅ Connect FYERS", type="primary"):
                from urllib.parse import urlparse, parse_qs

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
                    st.error("URL मध्ये auth_code सापडला नाही.")
