def login_with_pin(pin):
  try:
    cid = st.secrets["FYERS_CLIENT_ID"].strip()
    sec = st.secrets["FYERS_SECRET_ID"].strip()
    fy_id = st.secrets["FYERS_USER_ID"].strip()
    totp_key = st.secrets["FYERS_TOTP_KEY"].strip().replace(" ", "")
    redirect_uri = "https://" + "https://google.com"

    u1 = "https://" + "api-t2.fyers.in/vagator/v2/send_login_otp_v2"
    u2 = "https://" + "api-t2.fyers.in/vagator/v2/verify_otp"
    u3 = "https://" + "api-t2.fyers.in/vagator/v2/verify_pin_v2"
    u4 = "https://" + "api-t1.fyers.in/api/v3/token"
    u5 = "https://" + "api-t1.fyers.in/api/v3/validate-authcode"

    # 1. Verify User ID
    r1 = requests.post(
        u1,
        json={"fy_id": base64.b64encode(fy_id.encode()).decode(), "app_id": "2"},
    ).json()
    if "request_key" not in r1:
      return None, f"User ID Error: {r1.get('message', r1)}"

    # 2. Verify Auto TOTP
    otp = pyotp.TOTP(totp_key).now()
    r2 = requests.post(
        u2,
        json={"request_key": r1["request_key"], "otp": otp},
    ).json()
    if "request_key" not in r2:
      return None, f"TOTP Error: {r2.get('message', r2)}"

    # 3. Verify 4-Digit PIN
    r3 = requests.post(
        u3,
        json={
            "request_key": r2["request_key"],
            "identity_type": "pin",
            "identifier": base64.b64encode(str(pin).encode()).decode(),
        },
    ).json()
    if "data" not in r3 or "access_token" not in r3["data"]:
      return None, f"PIN Error: {r3.get('message', 'चुकीचा PIN')}"

    # 4. Get Auth Code
    app_id_prefix, app_type = cid.split("-")
    headers = {"authorization": f"Bearer {r3['data']['access_token']}"}
    payload = {
        "fyers_id": fy_id,
        "app_id": app_id_prefix,
        "redirect_uri": redirect_uri,
        "appType": app_type,
        "code_challenge": "",
        "state": "sample",
        "scope": "",
        "nonce": "",
        "response_type": "code",
        "create_cookie": True,
    }
    r4 = requests.post(u4, headers=headers, json=payload).json()
    if "Url" not in r4:
      return None, f"Token URL Error: {r4.get('message', r4)}"

    auth_code = parse_qs(urlparse(r4["Url"]).query)["auth_code"][0]

    # 5. Generate Access Token
    app_id_hash = hashlib.sha256(f"{cid}:{sec}".encode()).hexdigest()
    r5 = requests.post(
        u5,
        json={
            "grant_type": "authorization_code",
            "appIdHash": app_id_hash,
            "code": auth_code,
        },
    ).json()

    if r5.get("access_token"):
      st.session_state.fy_client_id = cid
      return r5["access_token"], None
    return None, f"Final Token Error: {r5}"
  except Exception as e:
    return None, str(e)
