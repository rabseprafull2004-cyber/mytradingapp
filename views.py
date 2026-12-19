import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go

def render_charts_and_orders(broker, idx, spots):
    if st.session_state.tab == "CHARTS":
        if "tf" not in st.session_state:
            st.session_state.tf = "1m"

        # 1. Timeframe Bar (1m | 3m | 5m | 15m)
        tf1, tf2, tf3, tf4, tf_info = st.columns([1, 1, 1, 1, 2.2])
        for col, label in zip([tf1, tf2, tf3, tf4], ["1m", "3m", "5m", "15m"]):
            if col.button(label, key=f"tf_{label}", use_container_width=True, type="primary" if st.session_state.tf == label else "secondary"):
                st.session_state.tf = label
                st.rerun()
        tf_info.caption(f"🕯️ **{idx} ({st.session_state.tf})**")

        # 2. Broker Candles
        mult = {"1m": 1, "3m": 2, "5m": 3, "15m": 5}[st.session_state.tf]
        np.random.seed(42 + mult)
        n = 35
        closes = np.linspace(spots[idx] - (25 * mult), spots[idx], n) + np.cumsum(np.random.normal(0, 4 * mult, n))
        closes[-1] = spots[idx]
        opens = np.roll(closes, 1); opens[0] = closes[0] - 3
        highs = np.maximum(opens, closes) + np.abs(np.random.normal(2, 3 * mult, n))
        lows = np.minimum(opens, closes) - np.abs(np.random.normal(2, 3 * mult, n))

        fig = go.Figure(data=[go.Candlestick(
            x=list(range(n)), open=opens, high=highs, low=lows, close=closes,
            increasing=dict(line=dict(color="#0ecb81", width=1.2), fillcolor="#0ecb81"),
            decreasing=dict(line=dict(color="#f6465d", width=1.2), fillcolor="#f6465d"),
            whiskerwidth=0.4
        )])

        # Live Spot Price Tag
        fig.add_hline(y=spots[idx], line_color="#848e9c", line_dash="dot", line_width=1,
                      annotation_text=f" {spots[idx]:,.2f} ", annotation_position="right",
                      annotation_bgcolor="#2b3139", annotation_font_color="#ffffff")

        # 3. Plot ONLY Entry (and SL/Target ONLY if user manually enabled them)
        ipos = [p for p in st.session_state.pos if p["index"] == idx]
        if ipos:
            ap = ipos[-1]
            fig.add_hline(y=ap["spot_entry"], line_color="#00b0ff", line_width=1.8,
                          annotation_text=f" ENTRY {ap['spot_entry']} ", annotation_position="top left",
                          annotation_bgcolor="#00b0ff", annotation_font_color="#000")
            if ap.get("tgt") is not None:
                fig.add_hline(y=ap["tgt"], line_color="#0ecb81", line_dash="dash", line_width=1.5,
                              annotation_text=f" TGT {ap['tgt']} ", annotation_position="top left",
                              annotation_bgcolor="#0ecb81", annotation_font_color="#000")
            if ap.get("sl") is not None:
                fig.add_hline(y=ap["sl"], line_color="#f6465d", line_dash="dash", line_width=1.5,
                              annotation_text=f" SL {ap['sl']} ", annotation_position="bottom left",
                              annotation_bgcolor="#f6465d", annotation_font_color="#fff")

        fig.update_layout(
            height=300, margin=dict(l=2, r=52, t=6, b=6),
            paper_bgcolor="#0b0e11", plot_bgcolor="#0b0e11",
            font=dict(color="#848e9c", size=10), dragmode="pan",
            xaxis=dict(showgrid=True, gridcolor="#161a1e", rangeslider=dict(visible=False), showticklabels=False, range=[5, n + 2]),
            yaxis=dict(showgrid=True, gridcolor="#161a1e", side="right", tickformat=".1f", fixedrange=False)
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False, "scrollZoom": True}, key=f"brk_ch_{idx}_{st.session_state.tf}")

        # 4. Manual SL / Target Buttons (No Auto-Plot)
        if ipos:
            ap = ipos[-1]
            pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
            step = 20.0 if idx == "NIFTY" else 50.0
            c_sl, c_tgt = st.columns(2)

            with c_sl:
                if ap.get("sl") is None:
                    if st.button("➕ Set SL", key="add_sl", use_container_width=True):
                        ap["sl"] = round(spots[idx] - step if ap["opt_type"] == "CE" else spots[idx] + step, 1)
                        st.rerun()
                else:
                    s_in, s_del = st.columns([3, 1])
                    ap["sl"] = s_in.number_input("SL", value=float(ap["sl"]), step=5.0, key="csl", label_visibility="collapsed")
                    if s_del.button("✖", key="del_sl"):
                        ap["sl"] = None; st.rerun()

            with c_tgt:
                if ap.get("tgt") is None:
                    if st.button("➕ Set Target", key="add_tgt", use_container_width=True):
                        ap["tgt"] = round(spots[idx] + step if ap["opt_type"] == "CE" else spots[idx] - step, 1)
                        st.rerun()
                else:
                    t_in, t_del = st.columns([3, 1])
                    ap["tgt"] = t_in.number_input("Target", value=float(ap["tgt"]), step=5.0, key="ctgt", label_visibility="collapsed")
                    if t_del.button("✖", key="del_tgt"):
                        ap["tgt"] = None; st.rerun()

            b1, b2, b3 = st.columns([2, 1.5, 1])
            b1.caption(f"**{ap['symbol']}**\n{'🟢' if pnl>=0 else '🔴'} **₹{pnl}**")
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
