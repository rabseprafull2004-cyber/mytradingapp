import json
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


def render_charts_and_orders(broker, idx, spots):
  if st.session_state.tab == "CHARTS":
    if "tf" not in st.session_state:
      st.session_state.tf = "1m"

    tf1, tf2, tf3, tf4, tf_info = st.columns([1, 1, 1, 1, 2.2])
    for col, label in zip([tf1, tf2, tf3, tf4], ["1m", "3m", "5m", "15m"]):
      if col.button(
          label,
          key=f"tf_{label}",
          use_container_width=True,
          type="primary" if st.session_state.tf == label else "secondary",
      ):
        st.session_state.tf = label
        st.rerun()
    tf_info.caption(f"🕯️ **{idx} ({st.session_state.tf})**")

    mult = {"1m": 1, "3m": 2, "5m": 3, "15m": 5}[st.session_state.tf]
    np.random.seed(42 + mult)
    n = 35
    closes = np.linspace(
        spots[idx] - (25 * mult), spots[idx], n
    ) + np.cumsum(np.random.normal(0, 4 * mult, n))
    closes[-1] = spots[idx]
    opens = np.roll(closes, 1)
    opens[0] = closes[0] - 3
    highs = np.maximum(opens, closes) + np.abs(np.random.normal(2, 3 * mult, n))
    lows = np.minimum(opens, closes) - np.abs(np.random.normal(2, 3 * mult, n))
    candles = [
        {
            "o": round(float(o), 2),
            "h": round(float(h), 2),
            "l": round(float(l), 2),
            "c": round(float(c), 2),
        }
        for o, h, l, c in zip(opens, highs, lows, closes)
    ]

    ipos = [p for p in st.session_state.pos if p["index"] == idx]
    ap = ipos[-1] if ipos else None
    entry_p = ap["spot_entry"] if ap else "null"
    sl_p = ap["sl"] if (ap and ap.get("sl") is not None) else "null"
    tgt_p = ap["tgt"] if (ap and ap.get("tgt") is not None) else "null"

    html_chart = f"""
        <canvas id="brkChart" width="380" height="320" style="width:100%; height:320px; background:#0b0e11; border-radius:10px; border:1px solid #2b3139; touch-action:none;"></canvas>
        <script>
        const canvas = document.getElementById('brkChart');
        const ctx = canvas.getContext('2d');
        const candles = {json.dumps(candles)};
        const spot = {spots[idx]};
        let entryVal = {entry_p}, slVal = {sl_p}, tgtVal = {tgt_p};
        let dragging = null;

        let allPrices = candles.flatMap(c => [c.h, c.l]);
        if (entryVal !== null) allPrices.push(entryVal);
        if (slVal !== null) allPrices.push(slVal);
        if (tgtVal !== null) allPrices.push(tgtVal);
        const pad = {15 if idx == 'NIFTY' else 40};
        const minP = Math.min(...allPrices) - pad;
        const maxP = Math.max(...allPrices) + pad;

        const W = canvas.width, H = canvas.height, rightMargin = 55;
        const pToY = (p) => H - ((p - minP) / (maxP - minP)) * H;
        const yToP = (y) => Math.round((minP + ((H - y) / H) * (maxP - minP)) * 10) / 10;

        function drawLine(price, color, label, dashed) {{
            if (price === null) return;
            const y = pToY(price);
            ctx.save();
            ctx.strokeStyle = color;
            ctx.lineWidth = 1.5;
            if (dashed) ctx.setLineDash([5, 4]);
            ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W - rightMargin, y); ctx.stroke();
            ctx.setLineDash([]);
            ctx.fillStyle = color;
            ctx.fillRect(W - rightMargin, y - 9, rightMargin, 18);
            ctx.fillStyle = (color === '#f6465d') ? '#fff' : '#000';
            ctx.font = 'bold 9px sans-serif';
            ctx.fillText(price.toFixed(1), W - rightMargin + 3, y + 3);
            ctx.fillStyle = color;
            ctx.fillRect(4, y - 16, ctx.measureText(label).width + 8, 14);
            ctx.fillStyle = (color === '#f6465d') ? '#fff' : '#000';
            ctx.fillText(label, 8, y - 6);
            ctx.restore();
        }}

        function render() {{
            ctx.clearRect(0, 0, W, H);
            ctx.strokeStyle = '#161a1e'; ctx.lineWidth = 1;
            for (let i = 1; i < 6; i++) {{
                let gy = (H / 6) * i;
                ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W - rightMargin, gy); ctx.stroke();
                ctx.fillStyle = '#848e9c'; ctx.font = '9px sans-serif';
                ctx.fillText(yToP(gy).toFixed(0), W - rightMargin + 4, gy + 3);
            }}
            const cw = (W - rightMargin - 10) / candles.length;
            candles.forEach((c, i) => {{
                const x = 5 + i * cw + cw / 2;
                const isUp = c.c >= c.o;
                ctx.strokeStyle = isUp ? '#0ecb81' : '#f6465d';
                ctx.fillStyle = isUp ? '#0ecb81' : '#f6465d';
                ctx.beginPath(); ctx.moveTo(x, pToY(c.h)); ctx.lineTo(x, pToY(c.l)); ctx.stroke();
                const top = pToY(Math.max(c.o, c.c)), bot = pToY(Math.min(c.o, c.c));
                ctx.fillRect(x - cw * 0.32, top, cw * 0.64, Math.max(2, bot - top));
            }});
            drawLine(spot, '#848e9c', 'SPOT', true);
            drawLine(entryVal, '#00b0ff', 'ENTRY', false);
            drawLine(tgtVal, '#0ecb81', 'TGT ⇅', true);
            drawLine(slVal, '#f6465d', 'SL ⇅', true);
        }}

        canvas.addEventListener('pointerdown', (e) => {{
            const rect = canvas.getBoundingClientRect();
            const y = (e.clientY - rect.top) * (H / rect.height);
            if (slVal !== null && Math.abs(y - pToY(slVal)) < 20) dragging = 'SL';
            else if (tgtVal !== null && Math.abs(y - pToY(tgtVal)) < 20) dragging = 'TGT';
        }});
        canvas.addEventListener('pointermove', (e) => {{
            if (!dragging) return;
            const rect = canvas.getBoundingClientRect();
            const y = (e.clientY - rect.top) * (H / rect.height);
            if (dragging === 'SL') slVal = yToP(y);
            if (dragging === 'TGT') tgtVal = yToP(y);
            render();
        }});
        window.addEventListener('pointerup', () => {{ dragging = null; }});
        render();
        </script>
        """
    components.html(html_chart, height=325)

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
          if st.button("✖ Remove SL", key="del_sl", use_container_width=True):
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
      if b3.button("Exit ✖", key="cex", type="primary", use_container_width=True):
        broker.exit_market_order(
            ap["order_id"],
            ap["symbol"],
            ap["qty"],
            ap["ltp"],
            fyers_sym=ap.get("fyers_sym", ""),
        )
        st.session_state.hist.append(
            {**ap, "exit_price": ap["ltp"], "pnl": pnl, "status": "EXITED"}
        )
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
          if o2.button("Exit", key=f"ox_{x['order_id']}", use_container_width=True):
            broker.exit_market_order(
                x["order_id"],
                x["symbol"],
                x["qty"],
