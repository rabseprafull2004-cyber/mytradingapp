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
