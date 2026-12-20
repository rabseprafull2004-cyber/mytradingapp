import json
import numpy as np
import streamlit as st
import streamlit.components.v1 as components

BROKER_CHART_HTML = """
<div style="position:relative; width:100%; height:330px; background:#0d1117; border-radius:10px; border:1px solid #262c36; overflow:hidden;">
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
    ctx.strokeStyle = color; ctx.lineWidth = 1.2;
    if (dashed) ctx.setLineDash([3, 3]);
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W - rightMargin, y); ctx.stroke();
    ctx.setLineDash([]);

    ctx.font = 'bold 10px sans-serif';
    const lw = ctx.measureText(leftText).width + 12;
    ctx.fillStyle = bgFill; ctx.fillRect(6, y - 10, lw, 20);
    ctx.strokeStyle = color; ctx.lineWidth = 1; ctx.strokeRect(6, y - 10, lw, 20);
    ctx.fillStyle = '#ffffff'; ctx.fillText(leftText, 12, y + 3.5);

    const rw = ctx.measureText(rightText).width + 10;
    const rx = W - rightMargin - rw - 4;
    ctx.fillStyle = '#161b22'; ctx.fillRect(rx, y - 9, rw, 18);
    ctx.strokeStyle = '#30363d'; ctx.strokeRect(rx, y - 9, rw, 18);
    ctx.fillStyle = '#c9d1d9'; ctx.fillText(rightText, rx + 5, y + 3);

    ctx.fillStyle = color; ctx.fillRect(W - rightMargin, y - 9, rightMargin, 18);
    ctx.fillStyle = '#ffffff'; ctx.font = 'bold 9.5px sans-serif';
    ctx.fillText(price.toFixed(1), W - rightMargin + 4, y + 3);
    ctx.restore();
}

function render() {
    ctx.clearRect(0, 0, W, H);
    ctx.strokeStyle = '#161b22'; ctx.lineWidth = 1;
    for (let i = 1; i < 6; i++) {
        let gy = (H / 6) * i;
        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W - rightMargin, gy); ctx.stroke();
        ctx.fillStyle = '#6e7681'; ctx.font = '9px sans-serif';
        ctx.fillText(yToP(gy).toFixed(0), W - rightMargin + 5, gy + 3);
    }
    const cw = (W - rightMargin - 12) / candles.length;
    candles.forEach((c, i) => {
        const x = 6 + i * cw + cw / 2;
        const col = c.c >= c.o ? '#00c087' : '#f6465d';
        ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.moveTo(x, pToY(c.h)); ctx.lineTo(x, pToY(c.l)); ctx.stroke();
        const top = pToY(Math.max(c.o, c.c)), bot = pToY(Math.min(c.o, c.c));
        ctx.fillRect(x - cw * 0.34, top, cw * 0.68, Math.max(2, bot - top));
    });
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

def _render_charts(broker, idx, spots):
    st.session_state.setdefault("tf", "1m")
    tf_map = {"1m": "1", "3m": "3", "5m": "5", "15m": "15"}
    tf1, tf2, tf3, tf4, tf_info = st.columns([1, 1, 1, 1, 2.2])
    for col, label in zip([tf1, tf2, tf3, tf4], ["1m", "3m", "5m", "15m"]):
        if col.button(label, key=f"tf_{label}", use_container_width=True, type="primary" if st.session_state.tf == label else "secondary"):
            st.session_state.tf = label
            st.rerun()
    tf_info.caption(f"🕯️ **{idx} ({st.session_state.tf})**")

    candles = []
    if broker.is_connected():
        try:
            raw_c = broker.get_live_candles(idx, timeframe=tf_map[st.session_state.tf], limit=36)
            candles = [{"o": c["open"], "h": c["high"], "l": c["low"], "c": c["close"]} for c in raw_c]
        except Exception:
            candles = []

    if not candles:
        mult = {"1m": 1, "3m": 2, "5m": 3, "15m": 5}[st.session_state.tf]
        np.random.seed(42 + mult)
        closes = np.linspace(spots[idx] - (25 * mult), spots[idx], 36) + np.cumsum(np.random.normal(0, 4 * mult, 36))
        closes[-1] = spots[idx]
        opens = np.roll(closes, 1)
        opens[0] = closes[0] - 3
        highs = np.maximum(opens, closes) + np.abs(np.random.normal(2, 3 * mult, 36))
        lows = np.minimum(opens, closes) - np.abs(np.random.normal(2, 3 * mult, 36))
        candles = [{"o": round(float(o), 2), "h": round(float(h), 2), "l": round(float(l), 2), "c": round(float(c), 2)} for o, h, l, c in zip(opens, highs, lows, closes)]

    ipos = [p for p in st.session_state.pos if p["index"] == idx]
    ap = ipos[-1] if ipos else None
    html_chart = (
        BROKER_CHART_HTML.replace("__CANDLES__", json.dumps(candles))
        .replace("__SPOT__", str(spots[idx]))
        .replace("__ENTRY__", str(ap["spot_entry"]) if ap else "null")
        .replace("__SL__", str(ap["sl"]) if (ap and ap.get("sl") is not None) else "null")
        .replace("__TGT__", str(ap["tgt"]) if (ap and ap.get("tgt") is not None) else "null")
        .replace("__POS_SYM__", ap["symbol"] if ap else "")
        .replace("__PAD__", "15" if idx == "NIFTY" else "40")
    )
    components.html(html_chart, height=338)

    if not ap:
        st.caption(f"{idx} मध्ये कोणतीही पोझिशन चालू नाही.")
        return

    pnl = round((ap["ltp"] - ap["entry_price"]) * ap["qty"], 2)
    pnl_str = f":green[**● +₹{pnl:,.2f}**]" if pnl >= 0 else f":red[**● -₹{abs(pnl):,.2f}**]"
    step = 20.0 if idx == "NIFTY" else 50.0

    c1, c2 = st.columns(2)
    with c1:
        if ap.get("sl") is None:
            if st.button("➕ Add SL", key="add_sl", use_container_width=True):
                ap["sl"] = round(spots[idx] - step if ap["opt_type"] == "CE" else spots[idx] + step, 1)
                st.rerun()
        elif st.button("✖ Remove SL", key="del_sl", use_container_width=True):
            ap["sl"] = None
            st.rerun()
    with c2:
        if ap.get("tgt") is None:
            if st.button("➕ Add Target", key="add_tgt", use_container_width=True):
                ap["tgt"] = round(spots[idx] + step if ap["opt_type"] == "CE" else spots[idx] - step, 1)
                st.rerun()
        elif st.button("✖ Remove Target", key="del_tgt", use_container_width=True):
            ap["tgt"] = None
            st.rerun()

    with st.container(border=True):
        r1_a, r1_b = st.columns([2, 1.2])
        r1_a.markdown(f"**{ap['symbol']}**")
        r1_b.markdown(pnl_str)
        r2_a, r2_b = st.columns([2, 1])
        ap["tsl"] = r2_a.toggle("Trailing SL", value=ap["tsl"], key="ctsl")
        if r2_b.button("Exit ⊗", key="cex", type="secondary", use_container_width=True):
            broker.exit_market_order(ap["order_id"], ap["symbol"], ap["qty"], ap["ltp"], fyers_sym=ap.get("fyers_sym", ""))
            st.session_state.hist.append({**ap, "exit_price": ap["ltp"], "pnl": pnl, "status": "EXITED"})
            st.session_state.pos.remove(ap)
            st.rerun()

def _render_orders(broker):
    if st.session_state.pos:
        if st.button("🚨 EXIT ALL POSITIONS (Market)", type="secondary", use_container_width=True):
            for x in list(st.session_state.pos):
                xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                broker.exit_market_order(x["order_id"], x["symbol"], x["qty"], x["ltp"], fyers_sym=x.get("fyers_sym", ""))
                st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"})
            st.session_state.pos.clear()
            st.rerun()

    st.caption(f"**OPEN POSITIONS ({len(st.session_state.pos)})**")
    if st.session_state.pos:
        for i, p in enumerate(list(st.session_state.pos)):
            pnl = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
            pnl_txt = f":green[**● +₹{pnl:,.2f}**]" if pnl >= 0 else f":red[**● -₹{abs(pnl):,.2f}**]"
            with st.container(border=True):
                c_left, c_right = st.columns([2.4, 0.9])
                c_left.markdown(f"**{p['symbol']}**  \nQty: {p['qty']} | Buy: ₹{p['entry_price']:.2f} | LTP: ₹{p['ltp']:.2f}  \nP&L: {pnl_txt}")
