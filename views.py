import json
import numpy as np
import streamlit as st
import streamlit.components.v1 as components

CHART_HTML = """
<div style="width:100%;height:310px;background:#0d1117;border-radius:10px;border:1px solid #21262d;overflow:hidden;">
<canvas id="c" width="380" height="310" style="width:100%;height:310px;display:block;touch-action:none;"></canvas>
</div>
<script>
const cv=document.getElementById('c'),ctx=cv.getContext('2d'),cd=__CANDLES__,sp=__SPOT__,sym="__POS_SYM__";
let ev=__ENTRY__,sv=__SL__,tv=__TGT__,dr=null;
let ap=cd.flatMap(x=>[x.h,x.l]);if(ev!==null)ap.push(ev);if(sv!==null)ap.push(sv);if(tv!==null)ap.push(tv);
const minP=Math.min(...ap)-__PAD__,maxP=Math.max(...ap)+__PAD__,W=380,H=310,rm=50;
const p2y=p=>H-((p-minP)/(maxP-minP))*H,y2p=y=>Math.round((minP+((H-y)/H)*(maxP-minP))*10)/10;

function tag(p,col,bg,lt,rt,dsh){
  if(p===null)return;
  const y=Math.max(16,Math.min(H-16,p2y(p)));
  ctx.save();ctx.strokeStyle=col;ctx.lineWidth=1.2;
  if(dsh)ctx.setLineDash([3,3]);
  ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(W-rm,y);ctx.stroke();ctx.setLineDash([]);
  ctx.font='bold 9.5px sans-serif';
  const lw=ctx.measureText(lt).width+14;
  ctx.fillStyle=bg;ctx.fillRect(4,y-10,lw,20);
  ctx.strokeStyle=col;ctx.strokeRect(4,y-10,lw,20);
  ctx.fillStyle='#fff';ctx.fillText(lt,10,y+3.5);
  if(rt){
    const rw=ctx.measureText(rt).width+12,rx=W-rm-rw-4;
    ctx.fillStyle='#161b22';ctx.fillRect(rx,y-9,rw,18);
    ctx.strokeStyle='#30363d';ctx.strokeRect(rx,y-9,rw,18);
    ctx.fillStyle='#c9d1d9';ctx.fillText(rt,rx+6,y+3);
  }
  ctx.fillStyle=col;ctx.fillRect(W-rm,y-9,rm,18);
  ctx.fillStyle='#fff';ctx.font='bold 9px sans-serif';
  ctx.fillText(p.toFixed(0),W-rm+4,y+3);
  ctx.restore();
}

function draw(){
  ctx.clearRect(0,0,W,H);
  ctx.strokeStyle='#161b22';ctx.lineWidth=1;
  for(let i=1;i<6;i++){
    let gy=(H/6)*i;ctx.beginPath();ctx.moveTo(0,gy);ctx.lineTo(W-rm,gy);ctx.stroke();
    ctx.fillStyle='#6e7681';ctx.font='8.5px sans-serif';ctx.fillText(y2p(gy).toFixed(0),W-rm+4,gy+3);
  }
  const cw=(W-rm-10)/cd.length;
  cd.forEach((c,i)=>{
    const x=5+i*cw+cw/2,col=c.c>=c.o?'#00c087':'#f6465d';
    ctx.strokeStyle=col;ctx.fillStyle=col;ctx.lineWidth=1.1;
    ctx.beginPath();ctx.moveTo(x,p2y(c.h));ctx.lineTo(x,p2y(c.l));ctx.stroke();
    const t=p2y(Math.max(c.o,c.c)),b=p2y(Math.min(c.o,c.c));
    ctx.fillRect(x-cw*0.34,t,cw*0.68,Math.max(2,b-t));
  });
  const sy=p2y(sp);
  ctx.save();ctx.strokeStyle='#484f58';ctx.setLineDash([4,4]);
  ctx.beginPath();ctx.moveTo(0,sy);ctx.lineTo(W-rm,sy);ctx.stroke();
  ctx.fillStyle='#30363d';ctx.fillRect(W-rm,sy-9,rm,18);
  ctx.fillStyle='#fff';ctx.font='bold 9px sans-serif';ctx.fillText(sp.toFixed(0),W-rm+4,sy+3);
  ctx.restore();

  if(ev!==null)tag(ev,'#1f6feb','#0d2d62',`ENTRY: ${ev.toLocaleString()} | ${sym}`,'⊗ Exit',false);
  if(tv!==null)tag(tv,'#00c087','#0a362a',`TARGET: ${tv.toLocaleString()}`,'◇ Drag',true);
  if(sv!==null)tag(sv,'#f6465d','#3d141c',`SL: ${sv.toLocaleString()}`,'◇ Drag',true);
}

cv.onpointerdown=e=>{
  const y=(e.clientY-cv.getBoundingClientRect().top)*(H/cv.getBoundingClientRect().height);
  if(sv!==null&&Math.abs(y-p2y(sv))<22)dr='SL';
  else if(tv!==null&&Math.abs(y-p2y(tv))<22)dr='TGT';
};
cv.onpointermove=e=>{
  if(!dr)return;
  const y=(e.clientY-cv.getBoundingClientRect().top)*(H/cv.getBoundingClientRect().height);
  if(dr==='SL')sv=y2p(y);
  if(dr==='TGT')tv=y2p(y);
  draw();
};
cv.onpointerup=()=>{dr=null;};
draw();
</script>
"""


def _charts_view(broker, idx, spots):
    st.session_state.setdefault("tf", "1m")
    tf_map = {"1m": "1", "3m": "3", "5m": "5", "15m": "15"}

    cols = st.columns([1, 1, 1, 1])
    for col, lbl in zip(cols, ["1m", "3m", "5m", "15m"]):
        if col.button(
            lbl, key=f"tf_{lbl}", use_container_width=True,
            type="primary" if st.session_state.tf == lbl else "secondary"
        ):
            st.session_state.tf = lbl
            st.rerun()

    candles = []
    if broker.is_connected():
        try:
            raw = broker.get_live_candles(idx, timeframe=tf_map[st.session_state.tf], limit=36)
            candles = [{"o": c["open"], "h": c["high"], "l": c["low"], "c": c["close"]} for c in raw]
        except Exception:
            candles = []

    if not candles:
        m = {"1m": 1, "3m": 2, "5m": 3, "15m": 5}[st.session_state.tf]
        np.random.seed(42 + m)
        cl = np.linspace(spots[idx] - 25 * m, spots[idx], 36) + np.cumsum(np.random.normal(0, 4 * m, 36))
        cl[-1] = spots[idx]
        op = np.roll(cl, 1)
        op[0] = cl[0] - 3
        hi = np.maximum(op, cl) + np.abs(np.random.normal(2, 3 * m, 36))
        lo = np.minimum(op, cl) - np.abs(np.random.normal(2, 3 * m, 36))
        candles = [
            {"o": round(float(o), 2), "h": round(float(h), 2), "l": round(float(l), 2), "c": round(float(c), 2)}
            for o, h, l, c in zip(op, hi, lo, cl)
        ]

    ipos = [p for p in st.session_state.pos if p["index"] == idx]
    ap = ipos[-1] if ipos else None
    html = (
        CHART_HTML.replace("__CANDLES__", json.dumps(candles))
        .replace("__SPOT__", str(spots[idx]))
        .replace("__ENTRY__", str(ap["spot_entry"]) if ap else "null")
        .replace("__SL__", str(ap["sl"]) if (ap and ap.get("sl") is not None) else "null")
        .replace("__TGT__", str(ap["tgt"]) if (ap and ap.get("tgt") is not None) else "null")
        .replace("__POS_SYM__", ap["symbol"] if ap else "")
        .replace("__PAD__", "18" if idx == "NIFTY" else "45")
    )
    components.html(html, height=318, scrolling=False)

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

    with st.container(border=True):
        r1a, r1b = st.columns([2.2, 1.3])
        r1a.markdown(f"**{ap['symbol']}**")
        r1b.markdown(pnl_str)
        r2a, r2b = st.columns([2.2, 0.95])
        ap["tsl"] = r2a.toggle("Trailing SL", value=ap.get("tsl", False), key="ctsl")
        if r2b.button("Exit ⊗", key="cex", type="secondary", use_container_width=True):
            res = broker.exit_market_order(
                ap["order_id"], ap["symbol"], ap["qty"], ap["ltp"], fyers_sym=ap.get("fyers_sym", "")
            )
            if res.get("status") != "FAILED":
                st.session_state.hist.append({**ap, "exit_price": ap["ltp"], "pnl": pnl, "status": "EXITED"})
                st.session_state.pos.remove(ap)
                st.rerun()


def _orders_view(broker):
    if st.session_state.pos:
        if st.button("🚨 EXIT ALL POSITIONS (Market)", type="secondary", use_container_width=True):
            for x in list(st.session_state.pos):
                xp = round((x["ltp"] - x["entry_price"]) * x["qty"], 2)
                res = broker.exit_market_order(
                    x["order_id"], x["symbol"], x["qty"], x["ltp"], fyers_sym=x.get("fyers_sym", "")
                )
                if res.get("status") != "FAILED":
                    st.session_state.hist.append({**x, "exit_price": x["ltp"], "pnl": xp, "status": "EXIT ALL"})
                    st.session_state.pos.remove(x)
            st.rerun()

    st.markdown(
        f"<div style='font-size:0.72rem;color:#8b949e;font-weight:700;margin-top:4px;'>OPEN POSITIONS ({len(st.session_state.pos)})</div>",
        unsafe_allow_html=True
    )
    if st.session_state.pos:
        for i, p in enumerate(list(st.session_state.pos)):
            pnl = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
            pt = f":green[**● +₹{pnl:,.2f}**]" if pnl >= 0 else f":red[**● -₹{abs(pnl):,.2f}**]"
            with st.container(border=True):
                cl, cr = st.columns([2.4, 0.85])
                cl.markdown(
                    f"**{p['symbol']}**  \n"
                    f"<span style='font-size:0.72rem;color:#8b949e;'>Qty: {p['qty']} | Buy: ₹{p['entry_price']:.2f} | LTP: ₹{p['ltp']:.2f}</span>  \n"
                    f"P&L: {pt}",
                    unsafe_allow_html=True
                )
                if cr.button("Exit", key=f"ord_ex_{i}", type="secondary", use_container_width=True):
                    res = broker.exit_market_order(
                        p["order_id"], p["symbol"], p["qty"], p["ltp"], fyers_sym=p.get("fyers_sym", "")
                    )
                    if res.get("status") != "FAILED":
                        st.session_state.hist.append({**p, "exit_price": p["ltp"], "pnl": pnl, "status": "EXITED"})
                        st.session_state.pos.remove(p)
                        st.rerun()
    else:
        st.caption("सध्या कोणतीही ओपन पोझिशन नाही.")

    st.markdown("<div style='font-size:0.72rem;color:#8b949e;font-weight:700;margin-top:10px;'>ORDER HISTORY (Today)</div>", unsafe_allow_html=True)
    if st.session_state.hist:
        for h in reversed(st.session_state.hist):
            hp = h["pnl"]
            ht = f":green[**● +₹{hp:,.2f}**]" if hp >= 0 else f":red[**● -₹{abs(hp):,.2f}**]"
            st_val = h.get('status', 'EXITED')
            with st.container(border=True):
                hl, hr = st.columns([2.1, 1.2])
                hl.markdown(
                    f"**{h['symbol']}**  \n<span style='font-size:0.72rem;color:#8b949e;'>Qty: {h['qty']}</span>",
                    unsafe_allow_html=True
                )
                hr.markdown(
                    f"{ht}  \n<span style='font-size:0.65rem;background:#1c2128;padding:2px 6px;border-radius:4px;border:1px solid #30363d;color:#8b949e;'>{st_val}</span>",
                    unsafe_allow_html=True
                )
    else:
        st.caption("आजच्या ऑर्डर हिस्ट्रीमध्ये अजून कोणताही ट्रेड नाही.")


def render_charts_and_orders(broker, idx, spots):
    if st.session_state.tab == "CHARTS":
        _charts_view(broker, idx, spots)
    elif st.session_state.tab == "ORDERS":
        _orders_view(broker)
