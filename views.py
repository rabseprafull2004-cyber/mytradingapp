import json
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

BROKER_CHART_HTML = """
<div style="position:relative; width:100%; height:330px; background:#0d1117; border-radius:10px; border:1px solid #21262d; overflow:hidden;">
  <canvas id="brkChart" width="400" height="330" style="width:100%; height:330px; display:block; touch-action:none;"></canvas>
</div>
<script>
const canvas = document.getElementById('brkChart');
const ctx = canvas.getContext('2d');
const candles = __CANDLES__;
const spot = __SPOT__;
const posSym = "__POS_SYM__";
let entryVal = __ENTRY__, slVal = __SL__, tgtVal = __TGT__;
let dragging = null;

let allPrices = candles.flatMap(c => [c.h, c.l]);
if (entryVal !== null) allPrices.push(entryVal);
if (slVal !== null) allPrices.push(slVal);
if (tgtVal !== null) allPrices.push(tgtVal);
const pad = __PAD__;
const minP = Math.min(...allPrices) - pad;
const maxP = Math.max(...allPrices) + pad;

const W = canvas.width, H = canvas.height, rightMargin = 58;
const pToY = (p) => H - ((p - minP) / (maxP - minP)) * H;
const yToP = (y) => Math.round((minP + ((H - y) / H) * (maxP - minP)) * 10) / 10;

function drawBrokerTag(price, color, bgFill, leftText, rightText, dashed) {
    if (price === null) return;
    const y = Math.max(14, Math.min(H - 14, pToY(price)));
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.2;
    if (dashed) ctx.setLineDash([3, 3]);
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W - rightMargin, y); ctx.stroke();
    ctx.setLineDash([]);

    // Left Pill Box (e.g., TARGET: 25,650 or ENTRY: 25,728.55 | NIFTY 25800 CE)
    ctx.font = 'bold 10px sans-serif';
    const lw = ctx.measureText(leftText).width + 12;
    ctx.fillStyle = bgFill;
    ctx.fillRect(6, y - 10, lw, 20);
    ctx.strokeStyle = color;
    ctx.lineWidth = 1;
    ctx.strokeRect(6, y - 10, lw, 20);
    ctx.fillStyle = '#ffffff';
    ctx.fillText(leftText, 12, y + 3.5);

    // Right Drag/Exit Pill Box
    const rw = ctx.measureText(rightText).width + 10;
    const rx = W - rightMargin - rw - 4;
    ctx.fillStyle = '#161b22';
    ctx.fillRect(rx, y - 9, rw, 18);
    ctx.strokeStyle = '#30363d';
    ctx.strokeRect(rx, y - 9, rw, 18);
    ctx.fillStyle = '#c9d1d9';
    ctx.fillText(rightText, rx + 5, y + 3);

    // Right Price Axis Tag
    ctx.fillStyle = color;
    ctx.fillRect(W - rightMargin, y - 9, rightMargin, 18);
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 9.5px sans-serif';
    ctx.fillText(price.toFixed(1), W - rightMargin + 4, y + 3);
    ctx.restore();
}

function render() {
    ctx.clearRect(0, 0, W, H);
    // Grid lines
    ctx.strokeStyle = '#161b22'; ctx.lineWidth = 1;
    for (let i = 1; i < 6; i++) {
        let gy = (H / 6) * i;
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W - rightMargin, gy); ctx.stroke();
        ctx.fillStyle = '#6e7681'; ctx.font = '9px sans-serif';
        ctx.fillText(yToP(gy).toFixed(0), W - rightMargin + 5, gy + 3);
    }
    // Candles
    const cw = (W - rightMargin - 12) / candles.length;
    candles.forEach((c, i) => {
        const x = 6 + i * cw + cw / 2;
        const isUp = c.c >= c.o;
        const col = isUp ? '#00c087' : '#f6465d';
        ctx.strokeStyle = col;
        ctx.fillStyle = col;
        ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(x, pToY(c.h)); ctx.lineTo(x, pToY(c.l)); ctx.stroke();
        const top = pToY(Math.max(c.o, c.c)), bot = pToY(Math.min(c.o, c.c));
        ctx.fillRect(x - cw * 0.34, top, cw * 0.68, Math.max(2, bot - top));
    });

    // Spot line
    const sy = pToY(spot);
    ctx.save();
    ctx.strokeStyle = '#484f58'; ctx.setLineDash([4, 4]);
    ctx.beginPath(); ctx.moveTo(0, sy); ctx.lineTo(W - rightMargin, sy); ctx.stroke();
    ctx.fillStyle = '#30363d'; ctx.fillRect(W - rightMargin, sy - 9, rightMargin, 18);
    ctx.fillStyle = '#fff'; ctx.font = 'bold 9.5px sans-serif';
    ctx.fillText(spot.toFixed(1), W - rightMargin + 4, sy + 3);
    ctx.restore();

    if (entryVal !== null) drawBrokerTag(entryVal, '#1f6feb', '#0d2d62', `ENTRY: ${entryVal.toLocaleString()} | ${posSym}`, '⊗ Exit', false);
    if (tgtVal !== null) drawBrokerTag(tgtVal, '#00c087', '#0a362a', `TARGET: ${tgtVal.toLocaleString()}`, '◇ Drag', true);
    if (slVal !== null) drawBrokerTag(slVal, '#f6465d', '#3d141c', `SL: ${slVal.toLocaleString()}`, '◇ Drag', true);
}

canvas.addEventListener('pointerdown', (e) => {
    const rect = canvas.getBoundingClientRect();
    const y = (e.clientY - rect.top) * (H / rect.height);
    if (slVal !== null && Math.abs(y - pToY(slVal)) < 22) dragging = 'SL';
    else if (tgtVal !== null && Math.abs(y - pToY(tgtVal)) < 22) dragging = 'TGT';
});
canvas.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const rect = canvas.getBoundingClientRect();
    const y = (e.clientY - rect.top) * (H / rect.height);
    if (dragging === 'SL') slVal = yToP(y);
    if (dragging === 'TGT') tgtVal = yToP(y);
    render();
});
window.addEventListener('pointerup', () => { dragging = null; });
render();
</script>
"""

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
        n = 36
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
        entry_p = str(ap["spot_entry"]) if ap else "null"
        sl_p = str(ap["sl"]) if (ap and ap.get("sl") is not None) else "null"
        tgt_p = str(ap["tgt"]) if (ap and ap.get("tgt") is not None) else "null"
        pos_sym = ap["symbol"] if ap else ""
        pad_val = "15" if idx == "NIFTY" else "40"

        html_chart = (
            BROKER_CHART_HTML.replace("__CANDLES__", json.dumps(candles))
            .replace("__SPOT__", str(spots[idx]))
            .replace("__ENTRY__", entry_p)
            .replace("__SL__", sl_p)
            .replace("__TGT__", tgt_p)
            .replace("__POS_SYM__", pos_sym)
            .replace("__PAD__", pad_val)
        )
        components.html(html_chart, height=338)

        if ap:
            pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
            pnl_str = f":green[**+₹{pnl:,.2f}**]" if pnl >= 0 else f":red[**-₹{abs(pnl):,.2f}**]"
            step = 20.0 if idx == "NIFTY" else 50.0

            c1, c2 = st.columns(2)
            with c1:
                if ap.get("sl") is None:
                    if st.button("➕ Add SL", key="add_sl", use_container_width=True):
                        ap["sl"] = round(spots[idx] - step if ap["opt_type"] == "CE" else spots[idx] + step, 1)
                        st.rerun()
                else:
                    if st.button("✖ Remove SL", key="del_sl", use_container_width=True):
                        ap["sl"] = None
                        st.rerun()
            with c2:
                if ap.get("tgt") is None:
                    if st.button("➕ Add Target", key="add_tgt", use_container_width=True):
                        ap["tgt"] = round(spots[idx] + step if ap["opt_type"] == "CE" else spots[idx] - step, 1)
                        st.rerun()
                else:
                    if st.button("✖ Remove Target", key="del_tgt", use_container_width=True):
                        ap["tgt"] = None
                        st.rerun()

            # फोटोतील मधल्या स्क्रीनच्या तळाशी असलेले कार्ड
            with st.container(border=True):
                r1_a, r1_b = st.columns([2, 1.2])
                r1_a.markdown(f"**{ap['symbol']}**")
                r1_b.markdown(f"<div style='text-align:right'>{pnl_str}</div>", unsafe_allow_html=True)

                r2_a, r2_b = st.columns([2, 1])
                ap["tsl"] = r2_a.toggle("Trailing SL", value=ap["tsl"], key="ctsl")
                if r2_b.button("Exit ⊗", key="cex", type="secondary", use_container_width=True):
                    broker.exit_market_order(ap["order_id"], ap["symbol"], ap["qty"], ap["ltp"], fyers_sym=ap.get("fyers_sym", ""))
                    st.session_state.hist.append({**ap, "exit_price": ap["ltp"], "pnl": pnl, "status": "EXITED"})
                    st.session_state.pos.remove(ap)
                    st.rerun()
        else:
            st.caption(f"{idx} मध्ये कोणतीही पोझिशन चालू नाही.")

    elif st.session_state.tab == "ORDERS":
        if st.session_state.pos:
            if st.button("🚨 EXIT ALL POSITIONS (Market)", type="secondary", use_container_width=True):
                for x in list(st.session_state.pos):
                    xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
