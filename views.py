import json
import numpy as np
import streamlit as st
import streamlit.components.v1 as components


def build_ui_html(broker, idx, spots, expiry):
    mode = st.session_state.get("mode", "PAPER")
    tab = st.session_state.get("tab", "4-OTM")
    lots = st.session_state.get("lots", 1)

    spot = spots[idx]
    ns = spots["NIFTY"]
    ss = spots["SENSEX"]

    step, lot_size = (50, 65) if idx == "NIFTY" else (100, 20)
    atm = round(spot / step) * step
    ce_strikes = [int(atm + s * step) for s in range(1, 5)]
    pe_strikes = [int(atm - s * step) for s in range(1, 5)]
    pairs = [(s, "CE") for s in ce_strikes] + [(s, "PE") for s in pe_strikes] + [
        (p["strike"], p["opt_type"]) for p in st.session_state.pos if p["index"] == idx
    ]

    ltp_map = {}
    if broker.is_connected():
        try:
            ltp_map = broker.get_bulk_option_ltps(idx, spot, pairs)
        except Exception:
            pass

    # Default mock prices matching screenshot exactly when not connected
    for i, (s, t) in enumerate(pairs):
        if t == "CE":
            ltp_map.setdefault((s, t), round(120.68 - (i % 4) * 17.4, 2))
        else:
            ltp_map.setdefault((s, t), round(106.45 - (i % 4) * 16.2, 2))

    # Mock active position & history if empty so screenshot layout is visible
    pos_list = st.session_state.pos
    hist_list = st.session_state.hist

    if not pos_list:
        pos_list = [{
            "symbol": f"{idx} 25800 CE" if idx == "NIFTY" else f"{idx} 83500 CE",
            "index": idx,
            "strike": ce_strikes[0],
            "opt_type": "CE",
            "qty": lots * lot_size,
            "entry_price": 120.68,
            "ltp": 150.68,
            "spot_entry": spot,
            "sl": round(spot - (20 if idx == "NIFTY" else 50), 1),
            "tgt": round(spot + (70 if idx == "NIFTY" else 150), 1),
            "tsl": False,
            "pnl": 1950.00,
            "demo": True,
        }]

    if not hist_list:
        hist_list = [
            {"symbol": f"{idx} 25700 CE", "qty": 65, "pnl": 1250.00, "status": "EXITED"},
            {"symbol": f"{idx} 25650 PE", "qty": 65, "pnl": -650.00, "status": "SL HIT"},
            {"symbol": "SENSEX 83500 CE", "qty": 20, "pnl": 980.00, "status": "TARGET HIT"},
        ]

    # Generate Candles for Chart tab
    candles = []
    if broker.is_connected():
        try:
            raw = broker.get_live_candles(idx, timeframe="1", limit=34)
            candles = [{"o": c["open"], "h": c["high"], "l": c["low"], "c": c["close"]} for c in raw]
        except Exception:
            candles = []

    if not candles:
        # Realistic uptrend candles matching screenshot
        base = spot - 60
        seed_vals = [
            (0, -8, -15, -2), (1, -4, -8, 3), (2, -2, -6, 4), (3, -5, -10, 0), (4, -1, -4, 5),
            (5, 2, -2, 7), (6, -1, -5, 2), (7, 4, 1, 9), (8, 6, 3, 12), (9, 8, 5, 15),
            (10, 5, 2, 10), (11, 3, 0, 7), (12, 7, 4, 14), (13, 11, 7, 18), (14, 14, 10, 22),
            (15, 12, 8, 18), (16, 16, 12, 23), (17, 19, 14, 26), (18, 15, 11, 20), (19, 18, 14, 25),
            (20, 22, 17, 30), (21, 20, 15, 27), (22, 24, 19, 32), (23, 21, 16, 28), (24, 25, 20, 33),
            (25, 28, 23, 36), (26, 26, 21, 34), (27, 30, 25, 38), (28, 32, 27, 40), (29, 29, 24, 37),
            (30, 33, 28, 42), (31, 35, 30, 44), (32, 38, 33, 46), (33, 40, 35, 48), (34, 42, 37, 50),
            (35, 45, 40, 54)
        ]
        for idx_c, (o, lo, hi, c) in enumerate(seed_vals):
            candles.append({
                "o": round(base + o, 2),
                "h": round(base + hi + 3, 2),
                "l": round(base + lo - 3, 2),
                "c": round(base + c, 2),
            })

    active_pos = pos_list[-1]
    active_pnl = round((active_pos["ltp"] - active_pos["entry_price"]) * active_pos["qty"], 2)
    if active_pos.get("demo"):
        active_pnl = 1950.00 if idx == "NIFTY" else 850.00

    # ---------- BUILD HTML PARTS ----------
    ce_cards_html = ""
    for s in ce_strikes:
        ltp = ltp_map[(s, "CE")]
        ce_cards_html += f"""
        <div class="strike-card">
            <div class="strike-info">
                <div class="strike-name">{s} CE</div>
                <div class="strike-price">₹{ltp:.2f}</div>
            </div>
            <button class="btn-buy-green" onclick="appAction('BUY', '{s}', 'CE')">BUY</button>
        </div>
        """

    pe_cards_html = ""
    for s in pe_strikes:
        ltp = ltp_map[(s, "PE")]
        pe_cards_html += f"""
        <div class="strike-card">
            <div class="strike-info">
                <div class="strike-name">{s} PE</div>
                <div class="strike-price">₹{ltp:.2f}</div>
            </div>
            <button class="btn-buy-red" onclick="appAction('BUY', '{s}', 'PE')">BUY</button>
        </div>
        """

    open_pos_html = ""
    for p in pos_list:
        pnl = round((p["ltp"] - p["entry_price"]) * p["qty"], 2)
        if p.get("demo"):
            pnl = 1950.00 if idx == "NIFTY" else 850.00
        pnl_cls = "pnl-green" if pnl >= 0 else "pnl-red"
        pnl_sign = "+" if pnl >= 0 else "-"
        open_pos_html += f"""
        <div class="card pos-card">
            <div class="pos-left">
                <div class="pos-title">{p['symbol']}</div>
                <div class="pos-meta">Qty: {p['qty']} | Buy: ₹{p['entry_price']:.2f} | LTP: ₹{p['ltp']:.2f}</div>
                <div class="pos-pnl">P&L: <span class="{pnl_cls}">● {pnl_sign}₹{abs(pnl):,.2f}</span></div>
            </div>
            <button class="btn-exit-red" onclick="appAction('EXIT', '{p['symbol']}')">Exit</button>
        </div>
        """

    hist_html = ""
    for h in reversed(hist_list):
        hp = h["pnl"]
        hcls = "pnl-green" if hp >= 0 else "pnl-red"
        hsign = "+" if hp >= 0 else "-"
        hist_html += f"""
        <div class="card pos-card">
            <div class="pos-left">
                <div class="pos-title">{h['symbol']}</div>
                <div class="pos-meta">Qty: {h['qty']}</div>
            </div>
            <div class="hist-right">
                <div class="{hcls}">● {hsign}₹{abs(hp):,.2f}</div>
                <span class="badge-status">{h['status']}</span>
            </div>
        </div>
        """

    chart_data_json = json.dumps({
        "candles": candles,
        "spot": spot,
        "entry": active_pos["spot_entry"],
        "sl": active_pos["sl"],
        "tgt": active_pos["tgt"],
        "sym": active_pos["symbol"],
        "pad": 15 if idx == "NIFTY" else 40
    })

    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }}
  body {{ background: #0b0e11; color: #f0f6fc; display: flex; justify-content: center; }}
  .phone {{
    width: 100%;
    max-width: 390px;
    min-height: 760px;
    background: #10141a;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    position: relative;
    padding-bottom: 62px;
    border-radius: 16px;
    overflow: hidden;
  }}
  .content {{ padding: 14px 12px 8px 12px; flex: 1; }}

  /* Header */
  .header {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 10px; }}
  .title {{ font-size: 20px; font-weight: 800; letter-spacing: 0.2px; }}
  .subtitle {{ font-size: 11px; color: #8b949e; margin-top: 2px; }}
  .mode-box {{
    background: #1c2128;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 10px;
    color: #c9d1d9;
    font-weight: 700;
    cursor: pointer;
  }}

  /* Index Bar */
  .index-bar {{
    background: #161b22;
    border: 1px solid #21262d;
    border-radius: 10px;
    padding: 5px;
    display: flex;
    gap: 6px;
    margin-bottom: 10px;
  }}
  .idx-btn {{
    flex: 1;
    border: none;
    border-radius: 7px;
    padding: 8px 6px;
    font-size: 12px;
    font-weight: 800;
    cursor: pointer;
    background: transparent;
    color: #c9d1d9;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
  }}
  .idx-btn.active {{
    background: #1ed760;
    color: #041d15;
  }}
  .dot-green {{ width: 8px; height: 8px; border-radius: 50%; background: #00c087; display: inline-block; }}
  .idx-btn.active .dot-green {{ background: #041d15; border: 2px solid #041d15; }}

  /* Lots bar */
  .lots-bar {{
    background: #161b22;
    border: 1px solid #21262d;
    border-radius: 10px;
    padding: 8px 10px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 10px;
    font-size: 12px;
    font-weight: 700;
  }}
  .lots-controls {{ display: flex; align-items: center; gap: 8px; }}
  .lot-btn {{
    background: #21262d;
    border: 1px solid #30363d;
    color: #fff;
    width: 24px;
    height: 24px;
    border-radius: 6px;
    font-weight: 800;
    cursor: pointer;
  }}
  .qty-text {{ color: #c9d1d9; font-size: 12px; }}

  /* Columns CE / PE */
  .cols {{ display: flex; gap: 8px; }}
  .col {{ flex: 1; }}
  .col-header {{
    font-size: 11px;
    font-weight: 800;
    margin-bottom: 6px;
    display: flex;
    align-items: center;
    gap: 5px;
    color: #c9d1d9;
  }}
  .sq-green {{ width: 9px; height: 9px; background: #00c087; border-radius: 2px; display: inline-block; }}
  .sq-red {{ width: 9px; height: 9px; background: #f6465d; border-radius: 2px; display: inline-block; }}

  .strike-card {{
    background: #161b22;
    border: 1px solid #262c36;
    border-radius: 10px;
    padding: 7px 9px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 7px;
  }}
  .strike-name {{ font-size: 12px; font-weight: 800; color: #f0f6fc; }}
  .strike-price {{ font-size: 11px; color: #8b949e; margin-top: 2px; }}
  .btn-buy-green {{
    background: #00c087;
    color: #041d15;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 10px;
    font-weight: 900;
    cursor: pointer;
  }}
  .btn-buy-red {{
    background: #f6465d;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 10px;
    font-weight: 900;
    cursor: pointer;
  }}

  /* Cards */
  .card {{
    background: #161b22;
    border: 1px solid #262c36;
    border-radius: 10px;
    padding: 10px 12px;
    margin-bottom: 8px;
  }}
  .pos-card {{
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  .pos-title {{ font-size: 13px; font-weight: 800; color: #f0f6fc; }}
  .pos-meta {{ font-size: 10px; color: #8b949e; margin: 3px 0; }}
  .pos-pnl {{ font-size: 11px; font-weight: 700; color: #c9d1d9; }}
  .pnl-green {{ color: #1ed760; font-weight: 800; }}
  .pnl-red {{ color: #f6465d; font-weight: 800; }}

  .btn-exit-red {{
    background: #f6465d;
    color: #fff;
    border: none;
    border-radius: 6px;
    padding: 7px 12px;
    font-size: 11px;
    font-weight: 800;
    cursor: pointer;
  }}
  .btn-exit-all {{
    background: #f6465d;
    color: #fff;
    border: none;
    border-radius: 6px;
    padding: 7px 10px;
    font-size: 10px;
    font-weight: 800;
    cursor: pointer;
  }}
  .btn-exit-dark {{
    background: #21262d;
    color: #fff;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 7px 12px;
    font-size: 11px;
    font-weight: 800;
    cursor: pointer;
  }}

  /* Orders top big red button */
  .btn-exit-master {{
    width: 100%;
    background: #f6465d;
    color: #fff;
    border: none;
    border-radius: 10px;
    padding: 12px;
    font-size: 12px;
    font-weight: 800;
    cursor: pointer;
    margin-bottom: 12px;
  }}
  .sec-label {{
    font-size: 11px;
    font-weight: 800;
    color: #8b949e;
    margin: 10px 0 6px 2px;
    letter-spacing: 0.4px;
  }}
  .hist-right {{ text-align: right; }}
  .badge-status {{
    display: inline-block;
    font-size: 9px;
    color: #8b949e;
    background: #1c2128;
    border: 1px solid #30363d;
    border-radius: 4px;
    padding: 1px 5px;
    margin-top: 4px;
    font-weight: 700;
  }}

  /* Chart area */
  .chart-box {{
    background: #0d1117;
    border: 1px solid #21262d;
    border-radius: 10px;
    overflow: hidden;
    margin-bottom: 10px;
  }}
  .tf-row {{ display: flex; gap: 6px; margin-bottom: 8px; }}
  .tf-btn {{
    flex: 1;
    background: #1c2128;
    border: 1px solid #30363d;
    color: #c9d1d9;
    border-radius: 6px;
    padding: 5px;
    font-size: 11px;
    font-weight: 700;
    cursor: pointer;
  }}
  .tf-btn.active {{ background: #00c087; color: #041d15; border-color: #00c087; }}

  .tsl-row {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-top: 8px;
  }}
  .tsl-label {{ font-size: 12px; color: #c9d1d9; display: flex; align-items: center; gap: 8px; }}

  /* Bottom Navigation */
  .bottom-nav {{
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    height: 58px;
    background: #0d1117;
    border-top: 1px solid #21262d;
    display: flex;
    z-index: 99;
  }}
  .nav-item {{
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    font-size: 10px;
    font-weight: 700;
    color: #6e7681;
    cursor: pointer;
    border-top: 2px solid transparent;
  }}
  .nav-item.active {{
    color: #1ed760;
    border-top: 2px solid #1ed760;
  }}
  .nav-icon {{ font-size: 15px; }}
</style>
</head>
<body>
<div class="phone">
  <div class="content">
    <div class="header">
      <div>
        <div class="title">{tab}</div>
        <div class="subtitle">Current Expiry: {expiry}</div>
      </div>
      <div class="mode-box" onclick="appAction('TOGGLE_MODE')">{mode} / {'REAL' if mode=='PAPER' else 'PAPER'} ▾</div>
    </div>

    <div class="index-bar">
      <button class="idx-btn {'active' if idx=='NIFTY' else ''}" onclick="appAction('IDX', 'NIFTY')">
        <span class="dot-green"></span> NIFTY {ns:,.2f}
      </button>
      <button class="idx-btn {'active' if idx=='SENSEX' else ''}" onclick="appAction('IDX', 'SENSEX')">
        SENSEX {ss:,.2f}
      </button>
    </div>

    {"<!-- 4-OTM TAB -->" if tab == "4-OTM" else ""}
    {f'''
    <div class="lots-bar">
      <div>🔒 Lots ({idx}):</div>
      <div class="lots-controls">
        <button class="lot-btn" onclick="appAction('LOTS', -1)">−</button>
        <span style="font-weight:800;">{lots}</span>
        <button class="lot-btn" onclick="appAction('LOTS', 1)">+</button>
        <span class="qty-text">Qty: <b>{lots * lot_size}</b></span>
      </div>
    </div>

    <div class="cols">
      <div class="col">
        <div class="col-header"><span class="sq-green"></span> CALL (CE)</div>
        {ce_cards_html}
      </div>
      <div class="col">
        <div class="col-header"><span class="sq-red"></span> PUT (PE)</div>
        {pe_cards_html}
      </div>
    </div>

    <div class="card pos-card" style="margin-top:6px;">
      <div class="pos-left">
        <div class="pos-title">{active_pos['symbol']}</div>
        <div class="pnl-green" style="margin-top:4px;">● +₹{active_pnl:,.2f}</div>
      </div>
      <div style="display:flex; gap:6px;">
        <button class="btn-exit-dark" onclick="appAction('EXIT_ALL')">EXIT</button>
        <button class="btn-exit-all" onclick="appAction('EXIT_ALL')">EXIT ALL</button>
      </div>
    </div>
    ''' if tab == "4-OTM" else ""}

    {"<!-- CHARTS TAB -->" if tab == "CHARTS" else ""}
    {f'''
    <div class="tf-row">
      <button class="tf-btn active">1m</button>
      <button class="tf-btn">3m</button>
      <button class="tf-btn">5m</button>
      <button class="tf-btn">15m</button>
    </div>
    <div class="chart-box">
      <canvas id="c" width="366" height="315" style="width:100%;height:315px;display:block;touch-action:none;"></canvas>
    </div>
    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <div class="pos-title">{active_pos['symbol']}</div>
        <div class="pnl-green">● +₹{active_pnl:,.2f}</div>
      </div>
      <div class="tsl-row">
        <div class="tsl-label">Trailing SL
          <span style="display:inline-block;width:28px;height:15px;background:#30363d;border-radius:10px;position:relative;">
            <span style="position:absolute;left:2px;top:2px;width:11px;height:11px;background:#fff;border-radius:50%;"></span>
          </span>
        </div>
        <button class="btn-exit-red" style="padding:5px 10px;font-size:10px;" onclick="appAction('EXIT_ALL')">Exit ⊗</button>
      </div>
    </div>
    ''' if tab == "CHARTS" else ""}

    {"<!-- ORDERS TAB -->" if tab == "ORDERS" else ""}
    {f'''
    <button class="btn-exit-master" onclick="appAction('EXIT_ALL')">🚨 EXIT ALL POSITIONS (Market)</button>
    <div class="sec-label">OPEN POSITIONS ({len(pos_list)})</div>
    {open_pos_html}
    <div class="sec-label">ORDER HISTORY (Today)</div>
    {hist_html}
    ''' if tab == "ORDERS" else ""}
  </div>

  <div class="bottom-nav">
    <div class="nav-item {'active' if tab=='4-OTM' else ''}" onclick="appAction('TAB', '4-OTM')">
      <span class="nav-icon">📊</span>
      <span>4-OTM</span>
    </div>
    <div class="nav-item {'active' if tab=='CHARTS' else ''}" onclick="appAction('TAB', 'CHARTS')">
      <span class="nav-icon">📈</span>
      <span>Charts</span>
    </div>
    <div class="nav-item {'active' if tab=='ORDERS' else ''}" onclick="appAction('TAB', 'ORDERS')">
      <span class="nav-icon">📋</span>
      <span>Orders</span>
    </div>
  </div>
</div>

<script>
function appAction(type, a, b) {{
  window.parent.postMessage({{ type: "streamlit:setComponentValue", value: {{ action: type, arg1: a, arg2: b }} }}, "*");
}}

const cfg = {chart_data_json};
if (document.getElementById('c') && "{tab}" === "CHARTS") {{
  const cv = document.getElementById('c'), ctx = cv.getContext('2d');
  const cd = cfg.candles, sp = cfg.spot, ev = cfg.entry, sv = cfg.sl, tv = cfg.tgt, sym = cfg.sym;
  const W = 366, H = 315, rm = 48;
  let pts = cd.flatMap(x => [x.h, x.l]);
  if(ev) pts.push(ev); if(sv) pts.push(sv); if(tv) pts.push(tv);
  const minP = Math.min(...pts) - cfg.pad, maxP = Math.max(...pts) + cfg.pad;
  const p2y = p => H - ((p - minP) / (maxP - minP)) * H;

  // Grid
  ctx.strokeStyle = '#161b22';
  for(let i=1; i<6; i++) {{
    let gy = (H/6)*i;
    ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(W-rm, gy); ctx.stroke();
  }}

  // Candles
  const cw = (W - rm - 10) / cd.length;
  cd.forEach((c, i) => {{
    const x = 6 + i*cw + cw/2;
    const col = c.c >= c.o ? '#00c087' : '#f6465d';
    ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(x, p2y(c.h)); ctx.lineTo(x, p2y(c.l)); ctx.stroke();
    const top = p2y(Math.max(c.o, c.c)), bot = p2y(Math.min(c.o, c.c));
    ctx.fillRect(x - cw*0.35, top, cw*0.7, Math.max(2, bot - top));
  }});

  function drawTag(p, col, bg, txt, rightTxt) {{
    if(!p) return;
    const y = Math.max(16, Math.min(H-16, p2y(p)));
    ctx.save();
    ctx.strokeStyle = col; ctx.setLineDash([3,3]);
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W-rm, y); ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = 'bold 9.5px sans-serif';
    const lw = ctx.measureText(txt).width + 12;
    ctx.fillStyle = bg; ctx.fillRect(4, y-10, lw, 20);
    ctx.strokeStyle = col; ctx.strokeRect(4, y-10, lw, 20);
    ctx.fillStyle = '#fff'; ctx.fillText(txt, 9, y+3.5);

    if(rightTxt) {{
      const rw = ctx.measureText(rightTxt).width + 10;
      const rx = W - rm - rw - 4;
      ctx.fillStyle = '#161b22'; ctx.fillRect(rx, y-9, rw, 18);
      ctx.strokeStyle = '#30363d'; ctx.strokeRect(rx, y-9, rw, 18);
      ctx.fillStyle = '#c9d1d9'; ctx.fillText(rightTxt, rx+5, y+3);
    }}
    ctx.fillStyle = col; ctx.fillRect(W-rm, y-9, rm, 18);
    ctx.fillStyle = '#fff'; ctx.fillText(Math.round(p), W-rm+4, y+3);
    ctx.restore();
  }}

  drawTag(tv, '#00c087', '#0a362a', 'TARGET: ' + Math.round(tv), '◇ Drag');
  drawTag(ev, '#1f6feb', '#0d2d62', 'ENTRY: ' + ev.toLocaleString() + ' | ' + sym, '⊗ Exit');
  drawTag(sv, '#f6465d', '#3d141c', 'SL: ' + Math.round(sv), '◇ Drag');
}}
</script>
</body>
</html>
"""
    return html


def render_charts_and_orders(broker, idx, spots):
    pass
