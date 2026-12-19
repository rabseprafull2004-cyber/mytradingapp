if ap:
          pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
          pnl_str = (
              f":green[**+₹{pnl:,.2f}**]"
              if pnl >= 0
              else f":red[**-₹{abs(pnl):,.2f}**]"
          )
          step = 20.0 if idx == "NIFTY" else 50.0
          c1, c2 = st.columns(2)
          with c1:
            if ap.get("sl") is None:
              if st.button("➕ SL", key="add_sl", use_container_width=True):
                ap["sl"] = round(
                    spots[idx] - step
                    if ap["opt_type"] == "CE"
                    else spots[idx] + step,
                    1,
                )
                st.rerun()
            else:
              if st.button(
                  "✖ Remove SL", key="del_sl", use_container_width=True
              ):
                ap["sl"] = None
                st.rerun()
          with c2:
            if ap.get("tgt") is None:
              if st.button("➕ Target", key="add_tgt", use_container_width=True):
                ap["tgt"] = round(
                    spots[idx] + step
                    if ap["opt_type"] == "CE"
                    else spots[idx] - step,
                    1,
                )
                st.rerun()
            else:
              if st.button(
                  "✖ Remove Target", key="del_tgt", use_container_width=True
              ):
                ap["tgt"] = None
                st.rerun()

          b1, b2, b3 = st.columns([2, 1.5, 1])
          b1.markdown(f"**{ap['symbol']}**  \n{pnl_str}")
          ap["tsl"] = b2.toggle("Trailing SL", value=ap["tsl"], key="ctsl")
          if b3.button(
              "Exit ✖", key="cex", type="primary", use_container_width=True
          ):
            broker.exit_market_order(
                ap["order_id"],
                ap["symbol"],
                ap["qty"],
                ap["ltp"],
                fyers_sym=ap.get("fyers_sym", ""),
            )
            st.session_state.hist.append({
                **ap,
                "exit_price": ap["ltp"],
                "pnl": pnl,
                "status": "EXITED",
            })
            st.session_state.pos.remove(ap)
            st.rerun()
        else:
          st.caption(f"{idx} मध्ये कोणतीही पोझिशन चालू नाही.")

    elif st.session_state.tab == "ORDERS":
      if st.session_state.pos:
        tot = round(
            sum(
                (x["ltp"] - x["entry_price"]) * x["qty"]
                for x in st.session_state.pos
            ),
            2,
        )
        tot_txt = (
            f":green[**+₹{tot:,.2f}**]"
            if tot >= 0
            else f":red[**-₹{abs(tot):,.2f}**]"
        )
        with st.container(border=True):
          t_left, t_right = st.columns([2, 1.5])
          t_left.markdown(f"**TOTAL P&L ({len(st.session_state.pos)})**")
          t_right.markdown(f"### {tot_txt}")

        if st.button(
            "🚨 EXIT ALL POSITIONS (Market)",
            type="primary",
            use_container_width=True,
        ):
          for x in list(st.session_state.pos):
            xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
            broker.exit_market_order(
                x["order_id"],
                x["symbol"],
                x["qty"],
                x["ltp"],
                fyers_sym=x.get("fyers_sym", ""),
            )
            st.session_state.hist.append(
                {**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"}
            )
          st.session_state.pos.clear()
          st.rerun()

        for x in list(st.session_state.pos):
          pnl = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
          p_txt = (
              f":green[**+₹{pnl:,.2f}**]"
              if pnl >= 0
              else f":red[**-₹{abs(pnl):,.2f}**]"
          )
          badge = "🟢" if x["opt_type"] == "CE" else "🔴"
          with st.container(border=True):
            o1, o2 = st.columns([3, 1])
            o1.markdown(
                f"{badge} **{x['symbol']}** `Qty: {x['qty']}`  \nBuy:"
                f" **₹{x['entry_price']}** | LTP: **₹{x['ltp']}**  \nP&L:"
                f" {p_txt}"
            )
            if o2.button(
                "Exit", key=f"ox_{x['order_id']}", use_container_width=True
            ):
              broker.exit_market_order(
                  x["order_id"],
                  x["symbol"],
                  x["qty"],
                  x["ltp"],
                  fyers_sym=x.get("fyers_sym", ""),
              )
              st.session_state.hist.append(
                  {**x, "exit_price": x["ltp"], "pnl": pnl, "status": "EXITED"}
              )
              st.session_state.pos.remove(x)
              st.rerun()
      else:
        st.info("कोणतीही चालू पोझिशन नाही.")

      if st.session_state.hist:
        st.markdown("**📜 Order History**")
        st.dataframe(
            pd.DataFrame(st.session_state.hist)[
                ["symbol", "qty", "entry_price", "exit_price", "pnl", "status"]
            ],
            use_container_width=True,
        )
if ap:
          pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
          pnl_str = (
              f":green[**+₹{pnl:,.2f}**]"
              if pnl >= 0
              else f":red[**-₹{abs(pnl):,.2f}**]"
          )
          step = 20.0 if idx == "NIFTY" else 50.0
          c1, c2 = st.columns(2)
          with c1:
            if ap.get("sl") is None:
              if st.button("➕ SL", key="add_sl", use_container_width=True):
                ap["sl"] = round(
                    spots[idx] - step
                    if ap["opt_type"] == "CE"
                    else spots[idx] + step,
                    1,
                )
                st.rerun()
            else:
              if st.button(
                  "✖ Remove SL", key="del_sl", use_container_width=True
              ):
                ap["sl"] = None
                st.rerun()
          with c2:
            if ap.get("tgt") is None:
              if st.button("➕ Target", key="add_tgt", use_container_width=True):
                ap["tgt"] = round(
                    spots[idx] + step
                    if ap["opt_type"] == "CE"
                    else spots[idx] - step,
                    1,
                )
                st.rerun()
            else:
              if st.button(
                  "✖ Remove Target", key="del_tgt", use_container_width=True
              ):
                ap["tgt"] = None
                st.rerun()

          b1, b2, b3 = st.columns([2, 1.5, 1])
          b1.markdown(f"**{ap['symbol']}**  \n{pnl_str}")
          ap["tsl"] = b2.toggle("Trailing SL", value=ap["tsl"], key="ctsl")
          if b3.button(
              "Exit ✖", key="cex", type="primary", use_container_width=True
          ):
            broker.exit_market_order(
                ap["order_id"],
                ap["symbol"],
                ap["qty"],
                ap["ltp"],
                fyers_sym=ap.get("fyers_sym", ""),
            )
            st.session_state.hist.append({
                **ap,
                "exit_price": ap["ltp"],
                "pnl": pnl,
                "status": "EXITED",
            })
            st.session_state.pos.remove(ap)
            st.rerun()
        else:
          st.caption(f"{idx} मध्ये कोणतीही पोझिशन चालू नाही.")

    elif st.session_state.tab == "ORDERS":
      if st.session_state.pos:
        tot = round(
            sum(
                (x["ltp"] - x["entry_price"]) * x["qty"]
                for x in st.session_state.pos
            ),
            2,
        )
        tot_txt = (
            f":green[**+₹{tot:,.2f}**]"
            if tot >= 0
            else f":red[**-₹{abs(tot):,.2f}**]"
        )
        with st.container(border=True):
          t_left, t_right = st.columns([2, 1.5])
          t_left.markdown(f"**TOTAL P&L ({len(st.session_state.pos)})**")
          t_right.markdown(f"### {tot_txt}")

        if st.button(
            "🚨 EXIT ALL POSITIONS (Market)",
            type="primary",
            use_container_width=True,
        ):
          for x in list(st.session_state.pos):
            xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
            broker.exit_market_order(
                x["order_id"],
                x["symbol"],
                x["qty"],
                x["ltp"],
                fyers_sym=x.get("fyers_sym", ""),
            )
            st.session_state.hist.append(
                {**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"}
            )
          st.session_state.pos.clear()
          st.rerun()

        for x in list(st.session_state.pos):
          pnl = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
          p_txt = (
              f":green[**+₹{pnl:,.2f}**]"
              if pnl >= 0
              else f":red[**-₹{abs(pnl):,.2f}**]"
          )
          badge = "🟢" if x["opt_type"] == "CE" else "🔴"
          with st.container(border=True):
            o1, o2 = st.columns([3, 1])
            o1.markdown(
                f"{badge} **{x['symbol']}** `Qty: {x['qty']}`  \nBuy:"
                f" **₹{x['entry_price']}** | LTP: **₹{x['ltp']}**  \nP&L:"
                f" {p_txt}"
            )
            if o2.button(
                "Exit", key=f"ox_{x['order_id']}", use_container_width=True
            ):
              broker.exit_market_order(
                  x["order_id"],
                  x["symbol"],
                  x["qty"],
                  x["ltp"],
                  fyers_sym=x.get("fyers_sym", ""),
              )
              st.session_state.hist.append(
                  {**x, "exit_price": x["ltp"], "pnl": pnl, "status": "EXITED"}
              )
              st.session_state.pos.remove(x)
              st.rerun()
      else:
        st.info("कोणतीही चालू पोझिशन नाही.")

      if st.session_state.hist:
        st.markdown("**📜 Order History**")
        st.dataframe(
            pd.DataFrame(st.session_state.hist)[
                ["symbol", "qty", "entry_price", "exit_price", "pnl", "status"]
            ],
            use_container_width=True,
        )
