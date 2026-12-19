import streamlit as st
import pandas as pd
import plotly.graph_objects as go

def render_charts_and_orders(broker, idx, spots):
    if st.session_state.tab == "CHARTS":
        ipos = [p for p in st.session_state.pos if p["index"] == idx]
        df = pd.DataFrame(st.session_state.candles[idx])
        
        fig = go.Figure(data=[go.Candlestick(
            x=list(range(len(df))),
            open=df["open"], high=df["high"], low=df["low"], close=df["close"],
            increasing_line_color="#0ecb81", decreasing_line_color="#f6465d"
        )])

        if ipos:
            ap = ipos[-1]
            # ENTRY लाईन कायम स्पष्ट दिसेल
            fig.add_hline(y=ap["spot_entry"], line_color="#00b0ff", line_width=2, annotation_text=f"ENTRY: {ap['symbol']} ({ap['spot_entry']})")
            if ap["tgt"] is not None and ap["tgt"] > 0:
                fig.add_hline(y=ap["tgt"], line_color="#0ecb81", line_dash="dash", annotation_text=f"TARGET: {ap['tgt']}")
            if ap["sl"] is not None and ap["sl"] > 0:
                fig.add_hline(y=ap["sl"], line_color="#f6465d", line_dash="dash", annotation_text=f"SL: {ap['sl']}")

        fig.update_layout(
            height=290, margin=dict(l=5, r=5, t=10, b=10),
            paper_bgcolor="#11151c", plot_bgcolor="#11151c",
            font=dict(color="#848e9c", size=10),
            xaxis=dict(showgrid=True, gridcolor="#1e2329", rangeslider=dict(visible=False)),
            yaxis=dict(showgrid=True, gridcolor="#1e2329", side="right")
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        if ipos:
            ap = ipos[-1]
            pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
            s1, s2 = st.columns(2)
            sl_val = s1.number_input("SL (0 = Off)", value=float(ap["sl"] or 0.0), step=5.0, key="csl")
            tgt_val = s2.number_input("Target (0 = Off)", value=float(ap["tgt"] or 0.0), step=5.0, key="ctgt")
            ap["sl"] = sl_val if sl_val > 0 else None
            ap["tgt"] = tgt_val if tgt_val > 0 else None

            b1, b2, b3 = st.columns([2, 1.5, 1])
            b1.caption(f"**{ap['symbol']}**\n**₹{pnl}**")
            ap["tsl"] = b2.toggle("Trailing SL", value=ap["tsl"], key="ctsl")
            if b3.button("Exit ✖", key="cex", type="primary", use_container_width=True):
                broker.exit_market_order(ap["order_id"], ap["symbol"], ap["qty"], ap["ltp"])
                st.session_state.hist.append({**ap, "exit_price": ap["ltp"], "pnl": pnl, "status": "EXITED"})
                st.session_state.pos.remove(ap); st.rerun()
        else:
            st.caption(f"{idx} मध्ये कोणतीही पोझिशन चालू नाही.")

    elif st.session_state.tab == "ORDERS":
        if st.session_state.pos:
            if st.button("🚨 EXIT ALL POSITIONS (Market)", type="primary", use_container_width=True):
                for x in list(st.session_state.pos):
                    xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                    broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"])
                    st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"})
                st.session_state.pos.clear(); st.rerun()
            for x in list(st.session_state.pos):
                pnl = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                with st.container(border=True):
                    o1, o2 = st.columns([3, 1])
                    o1.caption(f"**{x['symbol']}** (Qty: {x['qty']})\nBuy: ₹{x['entry_price']} | LTP: ₹{x['ltp']} | **P&L: ₹{pnl}**")
                    if o2.button("Exit", key=f"ox_{x['order_id']}", use_container_width=True):
                        broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"])
                        st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": pnl, "status": "EXITED"})
                        st.session_state.pos.remove(x); st.rerun()
        else:
            st.info("कोणतीही चालू पोझिशन नाही.")
        if st.session_state.hist:
            st.caption("**Order History**")
            st.dataframe(pd.DataFrame(st.session_state.hist)[["symbol", "qty", "entry_price", "exit_price", "pnl", "status"]], use_container_width=True)
