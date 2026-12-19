import streamlit as st
import pandas as pd
import numpy as np
import streamlit.components.v1 as components

def render_charts_and_orders(broker, idx, spots):
    if st.session_state.tab == "CHARTS":
        if "tf" not in st.session_state:
            st.session_state.tf = "1m"

        # 1. Timeframe Bar
        tf1, tf2, tf3, tf4, tf_info = st.columns([1, 1, 1, 1, 2.2])
        for col, label in zip([tf1, tf2, tf3, tf4], ["1m", "3m", "5m", "15m"]):
            if col.button(label, key=f"tf_{label}", use_container_width=True, type="primary" if st.session_state.tf == label else "secondary"):
                st.session_state.tf = label
                st.rerun()
        tf_info.caption(f"🕯️ **{idx} ({st.session_state.tf})**")

        # 2. Candles Data
        mult = {"1m": 1, "3m": 2, "5m": 3, "15m": 5}[st.session_state.tf]
        np.random.seed(42 + mult)
        n = 40
        closes = np.linspace(spots[idx] - (25 * mult), spots[idx], n) + np.cumsum(np.random.normal(0, 4 * mult, n))
        closes[-1] = spots[idx]
        opens = np.roll(closes, 1); opens[0] = closes[0] - 3
        highs = np.maximum(opens, closes) + np.abs(np.random.normal(2, 3 * mult, n))
        lows = np.minimum(opens, closes) - np.abs(np.random.normal(2, 3 * mult, n))
        candle_js = [{"time": 1700000000 + i*60*mult, "open": round(float(o), 2), "high": round(float(h), 2), "low": round(float(l), 2), "close": round(float(c), 2)} for i, (o, h, l, c) in enumerate(zip(opens, highs, lows, closes))]

        ipos = [p for p in st.session_state.pos if p["index"] == idx]
        ap = ipos[-1] if ipos else None
        entry_p = ap["spot_entry"] if ap else "null"
        sl_p = ap["sl"] if (ap and ap.get("sl") is not None) else "null"
        tgt_p = ap["tgt"] if (ap and ap.get("tgt") is not None) else "null"

        # 3. True Broker Drag & Drop TradingView Chart (HTML5 Canvas)
        html_chart = f"""
        <div id="tvchart" style="width:100%; height:310px; border-radius:10px; overflow:hidden; position:relative;"></div>
        <script src="https://unpkg.com"></script>
        <script>
        const chart = LightweightCharts.createChart(document.getElementById('tvchart'), {{
            layout: {{ background: {{ type: 'solid', color: '#0b0e11' }}, textColor: '#848e9c' }},
            grid: {{ vertLines: {{ color: '#161a1e' }}, horzLines: {{ color: '#161a1e' }} }},
            crosshair: {{ mode: 0 }},
            rightPriceScale: {{ borderColor: '#2b3139' }},
            timeScale: {{ borderColor: '#2b3139', timeVisible: true }}
        }});
        const series = chart.addCandlestickSeries({{
            upColor: '#0ecb81', downColor: '#f6465d', borderVisible: false, wickUpColor: '#0ecb81', wickDownColor: '#f6465d'
        }});
        series.setData({candle_js});

        let entryVal = {entry_p}, slVal = {sl_p}, tgtVal = {tgt_p};
        let slLine = null, tgtLine = null, dragging = null;

        if (entryVal !== null) {{
            series.createPriceLine({{ price: entryVal, color: '#00b0ff', lineWidth: 2, lineStyle: 0, axisLabelVisible: true, title: 'ENTRY' }});
        }}
        if (tgtVal !== null) {{
            tgtLine = series.createPriceLine({{ price: tgtVal, color: '#0ecb81', lineWidth: 2, lineStyle: 2, axisLabelVisible: true, title: 'TGT ⇅ (Drag)' }});
        }}
        if (slVal !== null) {{
            slLine = series.createPriceLine({{ price: slVal, color: '#f6465d', lineWidth: 2, lineStyle: 2, axisLabelVisible: true, title: 'SL ⇅ (Drag)' }});
        }}

        const el = document.getElementById('tvchart');
        el.addEventListener('pointerdown', (e) => {{
            const rect = el.getBoundingClientRect();
            const price = series.coordinateToPrice(e.clientY - rect.top);
            if (slVal !== null && Math.abs(price - slVal) < 15) {{ dragging = 'SL'; chart.applyOptions({{ handleScroll: false }}); }}
            else if (tgtVal !== null && Math.abs(price - tgtVal) < 15) {{ dragging = 'TGT'; chart.applyOptions({{ handleScroll: false }}); }}
        }});
        window.addEventListener('pointermove', (e) => {{
            if (!dragging) return;
            const rect = el.getBoundingClientRect();
            const newPrice = Math.round(series.coordinateToPrice(e.clientY - rect.top) * 10) / 10;
            if (dragging === 'SL' && slLine) {{ slVal = newPrice; slLine.applyOptions({{ price: newPrice }}); }}
            if (dragging === 'TGT' && tgtLine) {{ tgtVal = newPrice; tgtLine.applyOptions({{ price: newPrice }}); }}
        }});
        window.addEventListener('pointerup', () => {{
            if (dragging) {{ dragging = null; chart.applyOptions({{ handleScroll: true }}); }}
        }});
        </script>
        """
        components.html(html_chart, height=315)

        # 4. Slim Controls Below Chart
        if ap:
            pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
            step = 20.0 if idx == "NIFTY" else 50.0
            c_sl, c_tgt = st.columns(2)
            with c_sl:
                if ap.get("sl") is None:
                    if st.button("➕ Set SL (Drag)", key="add_sl", use_container_width=True):
                        ap["sl"] = round(spots[idx] - step if ap["opt_type"] == "CE" else spots[idx] + step, 1); st.rerun()
                else:
                    s_in, s_del = st.columns([3, 1])
                    ap["sl"] = s_in.number_input("SL", value=float(ap["sl"]), step=5.0, key="csl", label_visibility="collapsed")
                    if s_del.button("✖", key="del_sl"): ap["sl"] = None; st.rerun()
            with c_tgt:
                if ap.get("tgt") is None:
                    if st.button("➕ Set Target (Drag)", key="add_tgt", use_container_width=True):
                        ap["tgt"] = round(spots[idx] + step if ap["opt_type"] == "CE" else spots[idx] - step, 1); st.rerun()
                else:
                    t_in, t_del = st.columns([3, 1])
                    ap["tgt"] = t_in.number_input("Target", value=float(ap["tgt"]), step=5.0, key="ctgt", label_visibility="collapsed")
                    if t_del.button("✖", key="del_tgt"): ap["tgt"] = None; st.rerun()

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
