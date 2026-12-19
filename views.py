import streamlit as st
import pandas as pd
from streamlit_lightweight_charts import renderLightweightCharts

def render_charts_and_orders(broker, idx, spots):
    if st.session_state.tab == "CHARTS":
        ipos = [p for p in st.session_state.pos if p["index"] == idx]
        lines = []
        if ipos:
            ap = ipos[-1]
            lines = [
                {"price": ap["tgt"], "color": "#0ecb81", "lineWidth": 2, "lineStyle": 2, "axisLabelVisible": True, "title": "TARGET"},
                {"price": ap["spot_entry"], "color": "#00b0ff", "lineWidth": 2, "lineStyle": 0, "axisLabelVisible": True, "title": f"ENTRY: {ap['symbol']}"},
                {"price": ap["sl"], "color": "#f6465d", "lineWidth": 2, "lineStyle": 2, "axisLabelVisible": True, "title": "SL"}
            ]
        opts = {"height": 270, "layout": {"background": {"type": "solid", "color": "#11151c"}, "textColor": "#848e9c"}, "grid": {"vertLines": {"color": "#1e2329"}, "horzLines": {"color": "#1e2329"}}, "timeScale": {"timeVisible": True}}
        renderLightweightCharts([{"chart": opts, "series": [{"type": "Candlestick", "data": st.session_state.candles[idx], "priceLines": lines}]}], key=f"ch_{idx}")
        if ipos:
            ap = ipos[-1]
            pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
            s1, s2 = st.columns(2)
            ap["sl"] = s1.number_input("SL (Spot)", value=float(ap["sl"]), step=5.0, key="csl")
            ap["tgt"] = s2.number_input("Target (Spot)", value=float(ap["tgt"]), step=5.0, key="ctgt")
            b1, b2, b3 = st.columns([2, 1.5, 1])
            b1.caption(f"**{ap['symbol']}**\n**₹{pnl}**")
            ap["tsl"] = b2.toggle("Trailing SL", value=ap["tsl"], key="ctsl")
            if b3.button("Exit ✖", key="cex", type="primary", use_container_width=True):
                broker.exit_market_order(ap["order_id"], ap["symbol"], ap["qty"], ap["ltp"])
                st.session_state.hist.append({**ap, "exit_price": ap["ltp"], "pnl": pnl, "status": "EXITED"})
                st.session_state.pos.remove(ap)
                st.rerun()
        else:
            st.caption(f"{idx} मध्ये कोणतीही पोझिशन चालू नाही.")

    elif st.session_state.tab == "ORDERS":
        if st.session_state.pos:
            if st.button("🚨 EXIT ALL POSITIONS (Market)", type="primary", use_container_width=True):
                for x in list(st.session_state.pos):
                    xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                    broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"])
                    st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"})
                st.session_state.pos.clear()
                st.rerun()
            for x in list(st.session_state.pos):
                pnl = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                with st.container(border=True):
                    o1, o2 = st.columns([3, 1])
                    o1.caption(f"**{x['symbol']}** (Qty: {x['qty']})\nBuy: ₹{x['entry_price']} | LTP: ₹{x['ltp']} | **P&L: ₹{pnl}**")
                    if o2.button("Exit", key=f"ox_{x['order_id']}", use_container_width=True):
                        broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"])
                        st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": pnl, "status": "EXITED"})
                        st.session_state.pos.remove(x)
                        st.rerun()
        else:
            st.info("कोणतीही चालू पोझिशन नाही.")
        if st.session_state.hist:
            st.caption("**Order History**")
            st.dataframe(pd.DataFrame(st.session_state.hist)[["symbol", "qty", "entry_price", "exit_price", "pnl", "status"]], use_container_width=True)
