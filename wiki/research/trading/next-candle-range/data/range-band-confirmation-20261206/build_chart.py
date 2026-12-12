"""Build a clean, theme-aware inline HTML report for Range-Band Confirmation Stages 1-3."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
AGG = ROOT / "aggregated"
OUT_HTML = ROOT / "confirmation_overview.html"

TOP10 = [
    "BTCUSDT", "ETHUSDT", "XRPUSDT", "BNBUSDT", "SOLUSDT",
    "TRXUSDT", "DOGEUSDT", "ADAUSDT", "HYPEUSDT", "LINKUSDT",
]
TFS = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]


def main() -> None:
    btc_slices = pd.read_csv(RESULTS / "BTCUSDT_1m_slices.csv")
    s2 = pd.read_csv(AGG / "stage2_top10_1m_summary.csv")
    s2_reg = pd.read_csv(AGG / "stage2_top10_1m_above2x.csv")
    s3 = pd.read_csv(AGG / "stage3_tf_ladder_summary.csv")
    s3_reg = pd.read_csv(AGG / "stage3_tf_ladder_above2x.csv")

    # Stage 1 series (26 BTC 1m fortnights)
    s1_labels = btc_slices[btc_slices["model"] == "fixed_atr14"]["test_start"].tolist()
    s1_series = {}
    for m in ("fixed_atr14", "q10_q90_atr14", "calibrated_sym_atr14", "q10_q90_dual_atr"):
        s1_series[m] = [round(v * 100, 2) for v in btc_slices[btc_slices["model"] == m]["coverage"].tolist()]

    # Stage 2 data (Top-10 1m)
    s2_data = []
    for sym in TOP10:
        sub = s2[s2["symbol"] == sym].set_index("model")
        rsub = s2_reg[s2_reg["symbol"] == sym].set_index("model")
        s2_data.append({
            "sym": sym.replace("USDT", ""),
            "fix": round(float(sub.loc["fixed_atr14", "pooled_cov"]) * 100, 2),
            "q": round(float(sub.loc["q10_q90_atr14", "pooled_cov"]) * 100, 2),
            "cal": round(float(sub.loc["calibrated_sym_atr14", "pooled_cov"]) * 100, 2),
            "dual": round(float(sub.loc["q10_q90_dual_atr", "pooled_cov"]) * 100, 2),
            "k": round(float(sub.loc["calibrated_sym_atr14", "k_median"]), 3),
            "fix2x": round(float(rsub.loc["fixed_atr14", "cov_above_2x"]) * 100, 1),
            "q2x": round(float(rsub.loc["q10_q90_atr14", "cov_above_2x"]) * 100, 1),
            "dual2x": round(float(rsub.loc["q10_q90_dual_atr", "cov_above_2x"]) * 100, 1),
        })

    # Stage 3 data (BTC, ETH, SOL across 1m..1d)
    s3_data = {}
    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT"):
        sub = s3[s3["symbol"] == sym]
        rsub = s3_reg[s3_reg["symbol"] == sym]
        rows = []
        for tf in TFS:
            ms = sub[sub["interval"] == tf].set_index("model")
            rs = rsub[rsub["interval"] == tf].set_index("model")
            rows.append({
                "tf": tf,
                "fix": round(float(ms.loc["fixed_atr14", "pooled_cov"]) * 100, 2),
                "q": round(float(ms.loc["q10_q90_atr14", "pooled_cov"]) * 100, 2),
                "cal": round(float(ms.loc["calibrated_sym_atr14", "pooled_cov"]) * 100, 2),
                "dual": round(float(ms.loc["q10_q90_dual_atr", "pooled_cov"]) * 100, 2),
                "k": round(float(ms.loc["calibrated_sym_atr14", "k_median"]), 3),
                "fix2x": round(float(rs.loc["fixed_atr14", "cov_above_2x"]) * 100, 1),
                "dual2x": round(float(rs.loc["q10_q90_dual_atr", "cov_above_2x"]) * 100, 1),
            })
        s3_data[sym.replace("USDT", "")] = rows

    payload = json.dumps({"s1_labels": s1_labels, "s1": s1_series, "s2": s2_data, "s3": s3_data})

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 0;
    font-family: var(--font-sans, system-ui, -apple-system, sans-serif);
    color: var(--foreground);
    font-size: 12px;
    line-height: 1.4;
  }}
  .stack {{ display: flex; flex-direction: column; gap: 16px; }}
  .panel {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius, 8px);
    padding: 16px;
  }}
  .panel-head {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .title {{ font-size: 13px; font-weight: 600; color: var(--foreground); }}
  .sub {{ font-size: 11px; color: var(--muted-foreground); }}
  .legend {{
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    font-size: 11px;
    color: var(--muted-foreground);
    margin-bottom: 8px;
  }}
  .leg-item {{ display: inline-flex; align-items: center; gap: 5px; }}
  .swatch {{ width: 10px; height: 10px; border-radius: 2px; display: inline-block; }}
  .swatch-line {{ width: 14px; height: 2.5px; display: inline-block; border-radius: 1px; }}
  svg {{ display: block; width: 100%; overflow: visible; }}
  .axis-text {{ fill: var(--muted-foreground); font-size: 10px; font-family: var(--font-mono, monospace); }}
  .grid-line {{ stroke: var(--border); stroke-width: 1; opacity: 0.65; }}
  .ref-line {{ stroke: var(--muted-foreground); stroke-width: 1; stroke-dasharray: 4 3; opacity: 0.7; }}
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
  }}
  .kpi {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius, 8px);
    padding: 12px;
  }}
  .kpi-label {{ font-size: 10px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted-foreground); }}
  .kpi-val {{ font-size: 17px; font-weight: 700; margin-top: 3px; font-family: var(--font-mono, monospace); }}
  .kpi-note {{ font-size: 10.5px; color: var(--muted-foreground); margin-top: 2px; }}
  .tabs {{ display: inline-flex; gap: 4px; }}
  .tab {{
    background: transparent;
    border: 1px solid var(--border);
    color: var(--muted-foreground);
    border-radius: 5px;
    padding: 2px 8px;
    font-size: 11px;
    cursor: pointer;
    font-family: var(--font-mono, monospace);
  }}
  .tab.active {{
    background: var(--primary);
    color: var(--primary-foreground);
    border-color: var(--primary);
  }}
  @media (max-width: 520px) {{
    .kpi-row {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  }}
</style>
</head>
<body>
<div class="stack">
  <div class="kpi-row">
    <div class="kpi">
      <div class="kpi-label">Stage 1 · BTC 1m Fixed</div>
      <div class="kpi-val" style="color:var(--chart-1)">69.31%</div>
      <div class="kpi-note">26 slices · Part 1 (72.95%) was max</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Top-10 1m · Q10/Q90</div>
      <div class="kpi-val" style="color:var(--chart-2)">80.1–80.6%</div>
      <div class="kpi-note">5.24M bars · std 0.88–1.42 pp</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">&gt;2× Shock Rescue (Dual)</div>
      <div class="kpi-val" style="color:var(--chart-3)">78.0–80.6%</div>
      <div class="kpi-note">vs 48–58% fixed / 60–72% ATR14-Q</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">TF Ladder · Fixed ATR14</div>
      <div class="kpi-val" style="color:var(--chart-4)">69% → 77%</div>
      <div class="kpi-note">Peaks 15m–1h (k troughs 1.05–1.06)</div>
    </div>
  </div>

  <div class="panel">
    <div class="panel-head">
      <div class="title">Stage 1 · BTCUSDT 1m Whole-Candle Coverage Across 26 Contiguous Fortnights</div>
      <div class="sub">Rolling 60d train → 14d test · 524,160 bars · Slice 26 = Part 1 holdout</div>
    </div>
    <div class="legend">
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-1)"></span>Close ± ATR(14) (69.3%)</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-2)"></span>Q10/Q90 ATR(14) (80.3%)</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-3)"></span>Q10/Q90 Dual ATR (80.2%)</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-4)"></span>Calibrated k×ATR(14) (80.0%)</span>
    </div>
    <svg id="chart1" viewBox="0 0 696 205" height="205"></svg>
  </div>

  <div class="panel">
    <div class="panel-head">
      <div class="title">Stage 2 · Top-10 Perps on 1m: Overall Coverage vs &gt;2× Volatility-Shock Regime</div>
      <div class="sub">26 slices each · 5.24M total bars · 0 gaps</div>
    </div>
    <div class="legend">
      <span class="leg-item"><span class="swatch" style="background:var(--chart-1)"></span>Fixed ATR(14)</span>
      <span class="leg-item"><span class="swatch" style="background:var(--chart-2)"></span>Q10/Q90 ATR(14)</span>
      <span class="leg-item"><span class="swatch" style="background:var(--chart-3)"></span>Q10/Q90 Dual ATR</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-5)"></span>Fixed ATR(14) on &gt;2× bars</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-3); border-top: 2px dashed var(--chart-3)"></span>Dual ATR on &gt;2× bars</span>
    </div>
    <svg id="chart2" viewBox="0 0 696 225" height="225"></svg>
  </div>

  <div class="panel">
    <div class="panel-head">
      <div class="title">Stage 3 · Timeframe Ladder (1m → 1d): Fixed Coverage, 80% Bands &amp; &gt;2× Shock Rescue</div>
      <div class="tabs" id="tfTabs">
        <button class="tab active" data-sym="BTC">BTC</button>
        <button class="tab" data-sym="ETH">ETH</button>
        <button class="tab" data-sym="SOL">SOL</button>
      </div>
    </div>
    <div class="legend">
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-1)"></span>Fixed ATR(14) (all bars)</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-2)"></span>Q10/Q90 ATR(14) (all bars)</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-4)"></span>Calibrated k×ATR(14) (all bars)</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-5)"></span>Fixed ATR(14) (&gt;2× shocks)</span>
      <span class="leg-item"><span class="swatch-line" style="background:var(--chart-3)"></span>Q10/Q90 Dual ATR (&gt;2× shocks)</span>
    </div>
    <svg id="chart3" viewBox="0 0 696 215" height="215"></svg>
  </div>
</div>

<script>
const D = {payload};
const NS = "http://www.w3.org/2000/svg";
function el(tag, attrs, parent, text) {{
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {{}})) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  if (parent) parent.appendChild(n);
  return n;
}}

// --- CHART 1: Stage 1 BTC 1m 26 slices ---
(function() {{
  const svg = document.getElementById("chart1");
  const m = {{l: 38, r: 16, t: 12, b: 28}}, W = 696 - m.l - m.r, H = 205 - m.t - m.b;
  const g = el("g", {{transform: `translate(${{m.l}},${{m.t}})`}}, svg);
  const yMin = 64, yMax = 88;
  const sx = i => (i / (D.s1_labels.length - 1)) * W;
  const sy = v => H - ((v - yMin) / (yMax - yMin)) * H;

  // Highlight slice 26 (Part 1)
  const x25 = sx(24.5), x26 = sx(25);
  el("rect", {{x: x25, y: 0, width: Math.max(12, W - x25 + 6), height: H, fill: "var(--accent)", opacity: 0.22, rx: 3}}, g);
  el("text", {{x: x26 - 2, y: 11, "text-anchor": "end", class: "axis-text", fill: "var(--foreground)"}}, g, "Part 1");

  [65, 70, 75, 80, 85].forEach(yv => {{
    const y = sy(yv);
    el("line", {{x1: 0, x2: W, y1: y, y2: y, class: yv === 80 ? "ref-line" : "grid-line"}}, g);
    el("text", {{x: -6, y: y + 3, "text-anchor": "end", class: "axis-text"}}, g, yv + "%");
  }});

  [0, 5, 10, 15, 20, 25].forEach(i => {{
    el("text", {{x: sx(i), y: H + 16, "text-anchor": "middle", class: "axis-text"}}, g, D.s1_labels[i].slice(2, 7));
  }});

  const specs = [
    ["calibrated_sym_atr14", "var(--chart-4)", 1.6, "4 2"],
    ["q10_q90_dual_atr", "var(--chart-3)", 1.8, ""],
    ["q10_q90_atr14", "var(--chart-2)", 2.2, ""],
    ["fixed_atr14", "var(--chart-1)", 2.2, ""],
  ];
  specs.forEach(([key, col, sw, dash]) => {{
    const pts = D.s1[key].map((v, i) => `${{sx(i).toFixed(1)}},${{sy(v).toFixed(1)}}`).join(" ");
    const attrs = {{fill: "none", stroke: col, "stroke-width": sw, points: pts}};
    if (dash) attrs["stroke-dasharray"] = dash;
    el("polyline", attrs, g);
    // Dot on Part 1 slice 26
    const lastV = D.s1[key][25];
    el("circle", {{cx: sx(25), cy: sy(lastV), r: 3, fill: col}}, g);
  }});
}})();

// --- CHART 2: Stage 2 Top-10 1m ---
(function() {{
  const svg = document.getElementById("chart2");
  const m = {{l: 38, r: 14, t: 12, b: 30}}, W = 696 - m.l - m.r, H = 225 - m.t - m.b;
  const g = el("g", {{transform: `translate(${{m.l}},${{m.t}})`}}, svg);
  const yMin = 45, yMax = 85;
  const sy = v => H - ((v - yMin) / (yMax - yMin)) * H;

  [50, 60, 70, 80].forEach(yv => {{
    const y = sy(yv);
    el("line", {{x1: 0, x2: W, y1: y, y2: y, class: yv === 80 ? "ref-line" : "grid-line"}}, g);
    el("text", {{x: -6, y: y + 3, "text-anchor": "end", class: "axis-text"}}, g, yv + "%");
  }});

  const n = D.s2.length, slot = W / n, bw = 12;
  const fix2xPts = [], dual2xPts = [];
  D.s2.forEach((row, i) => {{
    const cx = slot * (i + 0.5);
    const bars = [
      [row.fix, "var(--chart-1)", -bw * 1.15],
      [row.q, "var(--chart-2)", -bw * 0.05],
      [row.dual, "var(--chart-3)", bw * 1.05],
    ];
    bars.forEach(([v, col, dx]) => {{
      const y = sy(v);
      el("rect", {{x: cx + dx - bw/2, y, width: bw - 1.5, height: H - y, fill: col, rx: 2, opacity: 0.85}}, g);
    }});
    fix2xPts.push(`${{cx.toFixed(1)}},${{sy(row.fix2x).toFixed(1)}}`);
    dual2xPts.push(`${{cx.toFixed(1)}},${{sy(row.dual2x).toFixed(1)}}`);
    el("text", {{x: cx, y: H + 15, "text-anchor": "middle", class: "axis-text"}}, g, row.sym);
  }});
  el("polyline", {{fill: "none", stroke: "var(--chart-5)", "stroke-width": 2.1, points: fix2xPts.join(" ")}}, g);
  el("polyline", {{fill: "none", stroke: "var(--chart-3)", "stroke-width": 2.1, "stroke-dasharray": "4 3", points: dual2xPts.join(" ")}}, g);
  D.s2.forEach((row, i) => {{
    const cx = slot * (i + 0.5);
    el("circle", {{cx, cy: sy(row.fix2x), r: 3.2, fill: "var(--chart-5)"}}, g);
    el("circle", {{cx, cy: sy(row.dual2x), r: 3.2, fill: "var(--chart-3)", stroke: "var(--card)", "stroke-width": 1}}, g);
  }});
}})();

// --- CHART 3: Stage 3 Timeframe Ladder ---
function renderChart3(sym) {{
  const svg = document.getElementById("chart3");
  svg.innerHTML = "";
  const rows = D.s3[sym];
  const m = {{l: 38, r: 18, t: 14, b: 36}}, W = 696 - m.l - m.r, H = 215 - m.t - m.b;
  const g = el("g", {{transform: `translate(${{m.l}},${{m.t}})`}}, svg);
  const yMin = 40, yMax = 88;
  const sx = i => (i / (rows.length - 1)) * W;
  const sy = v => H - ((v - yMin) / (yMax - yMin)) * H;

  [45, 55, 65, 75, 80, 85].forEach(yv => {{
    const y = sy(yv);
    el("line", {{x1: 0, x2: W, y1: y, y2: y, class: yv === 80 ? "ref-line" : "grid-line"}}, g);
    el("text", {{x: -6, y: y + 3, "text-anchor": "end", class: "axis-text"}}, g, yv + "%");
  }});

  rows.forEach((r, i) => {{
    el("text", {{x: sx(i), y: H + 15, "text-anchor": "middle", class: "axis-text"}}, g, r.tf);
    el("text", {{x: sx(i), y: H + 28, "text-anchor": "middle", class: "axis-text", opacity: 0.75}}, g, "k=" + r.k.toFixed(2));
  }});

  const lines = [
    ["fix2x", "var(--chart-5)", 2.0, "4 2"],
    ["dual2x", "var(--chart-3)", 2.2, "4 2"],
    ["cal", "var(--chart-4)", 1.7, "2 2"],
    ["q", "var(--chart-2)", 2.2, ""],
    ["fix", "var(--chart-1)", 2.4, ""],
  ];
  lines.forEach(([k, col, sw, dash]) => {{
    const pts = rows.map((r, i) => `${{sx(i).toFixed(1)}},${{sy(r[k]).toFixed(1)}}`).join(" ");
    const attrs = {{fill: "none", stroke: col, "stroke-width": sw, points: pts}};
    if (dash) attrs["stroke-dasharray"] = dash;
    el("polyline", attrs, g);
    rows.forEach((r, i) => {{
      el("circle", {{cx: sx(i), cy: sy(r[k]), r: 3, fill: col}}, g);
    }});
  }});
}}
renderChart3("BTC");
document.querySelectorAll("#tfTabs .tab").forEach(btn => {{
  btn.addEventListener("click", () => {{
    document.querySelectorAll("#tfTabs .tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    renderChart3(btn.dataset.sym);
  }});
}});
</script>
</body>
</html>
"""
    OUT_HTML.write_text(html)
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
