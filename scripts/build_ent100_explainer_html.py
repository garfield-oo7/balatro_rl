"""Build the standalone, full-width MacBook interactive HTML explainer for v3_jm_silu_ent100.

Combines:
- Verified raw data bundle (notes/decisions/v3/jm_silu_ent100/explainer_data.json)
- GPT-6.3-Astra's animated visualization engine (site/assets/ent100/viz.css & viz.js)
- Nano Banana bespoke editorial illustrations (site/assets/ent100/*.jpg)
- Gemini 4 Neon's plain-language RL-for-Balatro-players narrative prose

Usage:
    .venvs/py-j130-fast/bin/python scripts/build_ent100_explainer_html.py
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "notes/decisions/v3/jm_silu_ent100/explainer_data.json"
ASSETS_DIR = ROOT / "site/assets/ent100"
OUT_HTML = ROOT / "site/v3_jm_silu_ent100_explainer.html"
PREVIEW_HTML = Path("/Users/garfield007/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/34704106-8d6b-4f57-ab7a-b732066877ef/scratch/explainer_preview.html")


def build_html(inline_images: bool = False) -> str:
    data_text = DATA_PATH.read_text(encoding="utf-8").strip()
    viz_css = (ASSETS_DIR / "viz.css").read_text(encoding="utf-8")
    viz_js = (ASSETS_DIR / "viz.js").read_text(encoding="utf-8")

    def img_src(filename: str) -> str:
        p = ASSETS_DIR / filename
        if inline_images:
            return str(p)
        return f"assets/ent100/{filename}"

    hero_img = img_src("hero_felt_table.jpg")
    tug_img = img_src("entropy_tug_of_war.jpg")
    shop_img = img_src("shop_contrast.jpg")
    road_img = img_src("road_to_50pct.jpg")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Decoupled Entropy in Balatro RL: 200M vs 300M Interactive Explainer</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@500;600;700&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@400;500;600&display=swap">
<style>
:root {{
  --bg: #f4f0e6;
  --fg: #1c221e;
  --muted: #556159;
  --panel: #fffdf8;
  --panel-alt: #f8f4ea;
  --line: #d8d1c0;
  --felt: #1e6b45;
  --felt-deep: #13482e;
  --felt-soft: #e2efe6;
  --chip: #bf3a3a;
  --chip-soft: #f6e3e1;
  --gold: #a97b1f;
  --gold-soft: #f3ead0;
  --accent-blue: #235c8a;
  --accent-blue-soft: #e0ecf5;
  --accent-purple: #6b428a;
  --ink-code: #17231e;
  --shadow: 0 10px 28px rgba(19, 44, 30, 0.08);
  --font-display: "Chakra Petch", "Avenir Next Condensed", "Helvetica Neue", Arial, sans-serif;
  --font-body: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
  --font-mono: "IBM Plex Mono", "SFMono-Regular", Menlo, Consolas, monospace;
}}
@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    --bg: #0c1712;
    --fg: #ebe8de;
    --muted: #9aa99f;
    --panel: #13221a;
    --panel-alt: #182b21;
    --line: #273c31;
    --felt: #45b67f;
    --felt-deep: #2b8a5b;
    --felt-soft: #153325;
    --chip: #e4675f;
    --chip-soft: #391d1d;
    --gold: #dfb24c;
    --gold-soft: #332912;
    --accent-blue: #6bb2e8;
    --accent-blue-soft: #152b3d;
    --accent-purple: #b58ee0;
    --ink-code: #08110d;
    --shadow: 0 14px 36px rgba(0, 0, 0, 0.38);
    color-scheme: dark;
  }}
}}
:root[data-theme="dark"] {{
  --bg: #0c1712;
  --fg: #ebe8de;
  --muted: #9aa99f;
  --panel: #13221a;
  --panel-alt: #182b21;
  --line: #273c31;
  --felt: #45b67f;
  --felt-deep: #2b8a5b;
  --felt-soft: #153325;
  --chip: #e4675f;
  --chip-soft: #391d1d;
  --gold: #dfb24c;
  --gold-soft: #332912;
  --accent-blue: #6bb2e8;
  --accent-blue-soft: #152b3d;
  --accent-purple: #b58ee0;
  --ink-code: #08110d;
  --shadow: 0 14px 36px rgba(0, 0, 0, 0.38);
  color-scheme: dark;
}}
* {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}
body {{
  margin: 0;
  background: var(--bg);
  color: var(--fg);
  font-family: var(--font-body);
  font-size: 16.5px;
  line-height: 1.62;
  -webkit-font-smoothing: antialiased;
}}
a {{ color: var(--felt); text-decoration-thickness: 1.5px; text-underline-offset: 3px; }}
a:hover {{ text-decoration-thickness: 2px; }}
code {{
  font-family: var(--font-mono);
  font-size: 0.87em;
  background: var(--felt-soft);
  padding: 1px 6px;
  border-radius: 4px;
}}

/* Full-width MacBook layout shell */
.shell {{
  width: 100%;
  max-width: min(96vw, 1680px);
  margin: 0 auto;
  padding: 0 24px 96px;
}}

/* Sticky top navigation bar */
.topbar {{
  position: sticky;
  top: 0;
  z-index: 60;
  background: color-mix(in srgb, var(--bg) 92%, transparent);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--line);
}}
.topbar-inner {{
  width: 100%;
  max-width: min(96vw, 1680px);
  margin: 0 auto;
  padding: 10px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}}
.brand {{
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 0.95rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--felt);
  display: flex;
  align-items: center;
  gap: 10px;
}}
.brand-dot {{
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--felt);
  box-shadow: 0 0 0 4px var(--felt-soft);
}}
.nav-links {{
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}}
.nav-links a {{
  font-family: var(--font-display);
  font-size: 0.82rem;
  font-weight: 600;
  letter-spacing: 0.03em;
  text-decoration: none;
  color: var(--muted);
  padding: 5px 10px;
  border-radius: 6px;
  transition: background 150ms ease, color 150ms ease;
}}
.nav-links a:hover {{
  background: var(--felt-soft);
  color: var(--felt);
}}
.theme-btn {{
  font-family: var(--font-display);
  font-size: 0.8rem;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  background: var(--panel);
  color: var(--fg);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 6px 14px;
  cursor: pointer;
}}
.theme-btn:hover {{ border-color: var(--felt); color: var(--felt); }}

/* Typography */
h1, h2, h3, h4 {{
  font-family: var(--font-display);
  line-height: 1.15;
  margin: 0;
  text-wrap: balance;
}}
h1 {{ font-size: clamp(2.2rem, 3.6vw, 3.4rem); font-weight: 700; letter-spacing: -0.015em; }}
h2 {{ font-size: clamp(1.55rem, 2.3vw, 2.15rem); font-weight: 700; }}
h3 {{ font-size: 1.2rem; font-weight: 600; }}
.eyebrow {{
  font-family: var(--font-display);
  font-size: 0.78rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--felt);
}}
.section-head {{
  margin-top: 4rem;
  padding-top: 1.6rem;
  border-top: 2px solid var(--felt);
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
}}
.section-sub {{
  color: var(--muted);
  max-width: 72ch;
  margin-top: 8px;
  font-size: 1.02rem;
}}
p {{ margin: 0.8rem 0; }}
ul, ol {{ margin: 0.65rem 0; padding-left: 1.35rem; }}
li {{ margin: 0.35rem 0; }}

/* Hero widescreen split */
.hero {{
  padding: 36px 0 24px;
  display: grid;
  grid-template-columns: minmax(0, 1.08fr) minmax(0, 0.92fr);
  gap: 32px;
  align-items: center;
}}
.hero-copy .lede {{
  font-size: 1.14rem;
  max-width: 64ch;
  margin-top: 14px;
}}
.hero-meta {{
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 14px;
  font-family: var(--font-mono);
  font-size: 0.8rem;
  color: var(--muted);
}}
.pill {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--panel);
  border: 1px solid var(--line);
}}
.kpi-strip {{
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-top: 22px;
}}
.kpi {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 14px 16px;
  box-shadow: var(--shadow);
}}
.kpi.win {{ border-top: 3px solid var(--felt); }}
.kpi.warn {{ border-top: 3px solid var(--chip); }}
.kpi.gold {{ border-top: 3px solid var(--gold); }}
.kpi.blue {{ border-top: 3px solid var(--accent-blue); }}
.kpi .k-label {{
  font-family: var(--font-display);
  font-size: 0.74rem;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
}}
.kpi .k-val {{
  font-family: var(--font-display);
  font-size: clamp(1.55rem, 2.2vw, 2.05rem);
  font-weight: 700;
  margin-top: 4px;
  line-height: 1.1;
}}
.kpi .k-note {{
  font-size: 0.82rem;
  color: var(--muted);
  margin-top: 4px;
}}

/* Editorial illustration framing */
.art-frame {{
  margin: 0;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 16px;
  overflow: hidden;
  box-shadow: var(--shadow);
}}
.art-frame img {{
  width: 100%;
  height: auto;
  display: block;
}}
.art-frame figcaption {{
  padding: 10px 16px;
  font-size: 0.85rem;
  color: var(--muted);
  border-top: 1px solid var(--line);
  background: var(--panel-alt);
}}

/* Widescreen split content bands */
.split-band {{
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr);
  gap: 28px;
  align-items: start;
  margin-top: 22px;
}}
.split-band.reverse {{
  grid-template-columns: minmax(0, 1.12fr) minmax(0, 1fr);
}}
.prose-card {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 22px 26px;
  box-shadow: var(--shadow);
}}
.prose-card h3 {{ margin-bottom: 10px; }}
.prose-card p {{ max-width: 66ch; }}

.callout {{
  border-radius: 12px;
  padding: 16px 20px;
  margin: 16px 0;
  border-left: 4px solid var(--felt);
  background: var(--felt-soft);
}}
.callout.warn {{
  border-left-color: var(--chip);
  background: var(--chip-soft);
}}
.callout.gold {{
  border-left-color: var(--gold);
  background: var(--gold-soft);
}}
.callout strong {{ font-family: var(--font-display); letter-spacing: 0.02em; }}

/* Full-width visualization stage */
.viz-stage {{
  width: 100%;
  margin-top: 22px;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 20px 22px;
  box-shadow: var(--shadow);
}}
.viz-stage-head {{
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 14px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--line);
}}
.viz-stage-head .viz-badge {{
  font-family: var(--font-mono);
  font-size: 0.76rem;
  color: var(--muted);
  background: var(--panel-alt);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 3px 10px;
}}

/* Comparison tables & 3-column ledgers */
.table-wrap {{
  width: 100%;
  overflow-x: auto;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  box-shadow: var(--shadow);
}}
table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
}}
th, td {{
  padding: 11px 14px;
  text-align: left;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
}}
th {{
  font-family: var(--font-display);
  font-size: 0.8rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  background: var(--panel-alt);
}}
tr:last-child td {{ border-bottom: none; }}
tr.highlight td {{ background: color-mix(in srgb, var(--felt-soft) 55%, var(--panel)); }}
.num {{ font-family: var(--font-mono); text-align: right; white-space: nowrap; }}

.grid-3 {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 20px;
  margin-top: 22px;
}}
.ledger-card {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 20px 22px;
  box-shadow: var(--shadow);
}}
.ledger-card .tag {{
  display: inline-block;
  font-family: var(--font-display);
  font-size: 0.74rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  padding: 3px 10px;
  border-radius: 999px;
  margin-bottom: 10px;
}}
.tag-win {{ background: var(--felt-soft); color: var(--felt); }}
.tag-warn {{ background: var(--chip-soft); color: var(--chip); }}
.tag-gold {{ background: var(--gold-soft); color: var(--gold); }}

.glossary-grid {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-top: 20px;
}}
.gloss-card {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 16px 18px;
}}
.gloss-card h4 {{
  color: var(--felt);
  font-size: 1rem;
  margin-bottom: 6px;
}}
.gloss-card .balatro-map {{
  font-size: 0.88rem;
  color: var(--muted);
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--line);
}}

footer.page-foot {{
  margin-top: 4rem;
  padding-top: 1.5rem;
  border-top: 1px solid var(--line);
  color: var(--muted);
  font-size: 0.88rem;
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}}

/* Responsive breakpoints */
@media (max-width: 1180px) {{
  .hero, .split-band, .split-band.reverse {{ grid-template-columns: 1fr; }}
  .kpi-strip {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .grid-3, .glossary-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
@media (max-width: 680px) {{
  .shell {{ padding: 0 14px 64px; }}
  .topbar-inner {{ padding: 10px 14px; }}
  .kpi-strip, .grid-3, .glossary-grid {{ grid-template-columns: 1fr; }}
  .viz-stage {{ padding: 14px; }}
}}

/* Astra visualization styles */
{viz_css}
</style>
</head>
<body>

<nav class="topbar" aria-label="Section navigation">
  <div class="topbar-inner">
    <div class="brand"><span class="brand-dot"></span>Balatro RL · Entry 85 Explainer</div>
    <div class="nav-links">
      <a href="#overview">Scoreboard</a>
      <a href="#puzzle">200M vs 300M</a>
      <a href="#worked">Joker Moves</a>
      <a href="#tug-of-war">Entropy Tug-of-War</a>
      <a href="#macro-replays">Shop Paradox &amp; Replays</a>
      <a href="#ledger">Run Differences</a>
      <a href="#next-steps">Next Steps</a>
      <a href="#glossary">RL Glossary</a>
    </div>
    <button class="theme-btn" id="theme-toggle" type="button">Toggle Theme</button>
  </div>
</nav>

<main class="shell">

  <!-- HERO -->
  <section id="overview" class="hero">
    <div class="hero-copy">
      <div class="eyebrow">Red Deck · White Stake · Zero Scripted Play · 22 Dec 2026</div>
      <h1>Why 200 Million Steps Set a Record, and Why 300 Million Scored Lower</h1>
      <p class="lede">
        Our Balatro AI trains from scratch using reinforcement learning. In this experiment, we separated how fast the
        agent stops exploring from how fast it slows its learning updates. The 200M-step run hit a new 3-copy record of
        <strong>39.90%</strong> win rate and unlocked joker reordering on every copy. Extending the same recipe to
        300M steps dropped the win rate to <strong>38.10%</strong>. This page walks through what happened, why it
        happened on the Balatro board, and how the next run fixes it.
      </p>
      <div class="hero-meta">
        <span class="pill">Panel: V3_DEV (1,000 shared deals &times; 3 copies)</span>
        <span class="pill">Engine: jackdaw 1.3.0 (Rust)</span>
        <span class="pill">Code: <code>b407d365</code></span>
        <span class="pill">Prose: Gemini 4 Neon · Visuals: GPT-6.3-Astra</span>
      </div>
      <div class="kpi-strip">
        <div class="kpi win">
          <div class="k-label">Batch 0 (200M)</div>
          <div class="k-val">39.90%</div>
          <div class="k-note">New 3-copy record (1,197 / 3,000, sd 2.60 pp)</div>
        </div>
        <div class="kpi warn">
          <div class="k-label">Batch 1 (300M)</div>
          <div class="k-val">38.10%</div>
          <div class="k-note">&minus;1.80 pp vs 200M (1,143 / 3,000, sd 1.13 pp)</div>
        </div>
        <div class="kpi blue">
          <div class="k-label">Joker Moves Unlocked</div>
          <div class="k-val">6 / 6</div>
          <div class="k-note">75.1% and 74.8% hands on optimal order</div>
        </div>
        <div class="kpi gold">
          <div class="k-label">Ceiling Still Held By</div>
          <div class="k-val">46.3%</div>
          <div class="k-note">Earlier coupled 200M copy <code>s1</code></div>
        </div>
      </div>
    </div>
    <figure class="art-frame">
      <img src="{hero_img}" alt="Editorial illustration of a green casino felt card table with five ornate Joker cards, one golden card sliding to the right end, and eight ascending poker chip stacks representing Antes 1 through 8">
      <figcaption>Every agent plays full Red Deck Balatro from scratch: hand play, discards, shop buys, booster packs, vouchers, blind skips, and dragging jokers into scoring order.</figcaption>
    </figure>
  </section>

  <!-- VIZ 1: HERO RACE -->
  <div class="viz-stage">
    <div class="viz-stage-head">
      <div>
        <h3>Ante 1 to Ante 8 Boss Survival Race</h3>
        <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Every curve plays the exact same 1,000 Balatro deals per copy (3,000 games per recipe). Winning means beating the Ante 8 Boss Blind.</div>
      </div>
      <span class="viz-badge">Interactive · Replayable · Wilson 95% CIs</span>
    </div>
    <div id="viz-hero-race"></div>
  </div>

  <!-- SECTION 1: THE PUZZLE (200M VS 300M) -->
  <section id="puzzle">
    <div class="section-head">
      <div>
        <div class="eyebrow">1 · The Central Puzzle</div>
        <h2>More Training Usually Wins More Games. Why Did 300M Fall Behind 200M?</h2>
        <p class="section-sub">
          To read the charts below, you only need two reinforcement learning ideas. Think of the AI's neural network as
          its <strong>policy</strong>: its gut instinct for what to click in any Balatro situation. Two dials control
          how that policy changes over hundreds of millions of game turns.
        </p>
      </div>
    </div>

    <div class="split-band">
      <div class="prose-card">
        <h3>Two dials that steer learning</h3>
        <p>
          <strong>1. Learning rate (<code>lr</code>)</strong> sets how aggressively the AI rewrites its habits after
          every batch of games. Early on we set <code>lr</code> high (<code>3e-4</code>) so the network learns Balatro
          basics quickly. By the end of a run, we cool <code>lr</code> down tenfold (<code>3e-5</code>) so the policy
          settles into sharp, consistent play instead of thrashing.
        </p>
        <p>
          <strong>2. Entropy bonus (<code>ent_coef</code>)</strong> is the curiosity dial. <strong>Policy
          entropy</strong> measures how open-minded the AI still is. High entropy means it tries different packs,
          vouchers, hands, and joker swaps. Low entropy means it commits to one favorite habit almost every time.
        </p>
        <div class="callout gold">
          <strong>What we changed in this campaign:</strong> In the previous 200M run (<code>jm_silu_200m</code>),
          copy <code>s1</code> hit <strong>46.3%</strong>, while copies <code>s2</code> and <code>s3</code> stopped
          moving jokers completely (<code>31.1%</code> and <code>30.4%</code>). We hypothesized that keeping
          <code>ent_coef</code> high for 200M caused that starvation, so we decoupled the two dials:
          <code>ent_coef</code> dropped to its floor (<code>0.005</code>) at <strong>100M steps</strong> in both
          batches, while <code>lr</code> stretched across <strong>200M</strong> (Batch 0) or <strong>300M</strong>
          (Batch 1).
        </div>
        <p>
          Notice the surprise in the observatory below. Both batches tracked neck and neck at 100M (<code>25.43%</code>
          vs <code>24.50%</code>). Then, between 100M and 200M, Batch 1 fell <strong>7.20 percentage points behind</strong>
          Batch 0 (<code>32.70%</code> vs <code>39.90%</code>). Watch the <strong>Policy Entropy</strong> and
          <strong>Policy Churn (<code>approx_kl</code>)</strong> panels as you scrub past 100M to see why.
        </p>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Recipe (<code>lr</code> / <code>ent</code> decay)</th>
              <th class="num">100M</th>
              <th class="num">150M</th>
              <th class="num">200M</th>
              <th class="num">250M</th>
              <th class="num">300M</th>
              <th class="num">Copy SD</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><code>v3_noao200m</code> (no joker moves, 200M / 200M)</td>
              <td class="num">16.30%</td>
              <td class="num">23.43%</td>
              <td class="num">27.10%</td>
              <td class="num">-</td>
              <td class="num">-</td>
              <td class="num">0.98 pp</td>
            </tr>
            <tr>
              <td><code>jm_silu_100m</code> (100M / 100M)</td>
              <td class="num">31.67%</td>
              <td class="num">-</td>
              <td class="num">-</td>
              <td class="num">-</td>
              <td class="num">-</td>
              <td class="num">2.20 pp</td>
            </tr>
            <tr>
              <td><code>jm_silu_200m</code> (coupled 200M / 200M; 1 of 3 active)</td>
              <td class="num">20.73%</td>
              <td class="num">27.87%</td>
              <td class="num">35.93%</td>
              <td class="num">-</td>
              <td class="num">-</td>
              <td class="num">8.98 pp</td>
            </tr>
            <tr>
              <td><em>Ceiling ref: <code>jm_silu_200m s1</code> only</em></td>
              <td class="num"><em>24.5%</em></td>
              <td class="num"><em>34.4%</em></td>
              <td class="num"><strong><em>46.3%</em></strong></td>
              <td class="num">-</td>
              <td class="num">-</td>
              <td class="num"><em>1 copy</em></td>
            </tr>
            <tr class="highlight">
              <td><strong>Batch 0: <code>jm_silu_200m_ent100</code> (200M / 100M)</strong></td>
              <td class="num"><strong>25.43%</strong></td>
              <td class="num"><strong>33.87%</strong></td>
              <td class="num"><strong>39.90%</strong></td>
              <td class="num">-</td>
              <td class="num">-</td>
              <td class="num"><strong>2.60 pp</strong></td>
            </tr>
            <tr class="highlight">
              <td><strong>Batch 1: <code>jm_silu_300m_ent100</code> (300M / 100M)</strong></td>
              <td class="num">24.50%</td>
              <td class="num">-</td>
              <td class="num">32.70%</td>
              <td class="num">37.07%</td>
              <td class="num"><strong>38.10%</strong></td>
              <td class="num"><strong>1.13 pp</strong></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- VIZ 2: SYNCHRONIZED 0->300M OBSERVATORY -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Synchronized 0M to 300M Training Observatory</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Press Play or drag the timeline scrubber to watch Win Rate, Policy Entropy, KL Churn + Learning Rate, and Joker Moves evolve together.</div>
        </div>
        <span class="viz-badge">Full-Resolution Training Logs · 9 Seeds · 2&times;2 Synchronized Grid</span>
      </div>
      <div id="viz-scrubber"></div>
    </div>
  </section>

  <!-- SECTION 2: WHAT WORKED - JOKER MOVES -->
  <section id="worked">
    <div class="section-head">
      <div>
        <div class="eyebrow">2 · What Worked</div>
        <h2>All Six Seeds Unlocked Joker Reordering With Almost Zero Fidgeting</h2>
        <p class="section-sub">
          In Balatro, placing <code>+Mult</code> jokers to the left and <code>xMult</code> jokers (or
          <code>Blueprint</code> copying an <code>xMult</code>) to the right multiplies your score. Our AI receives zero
          rules telling it how to order jokers. It has to discover the math by playing millions of runs.
        </p>
      </div>
    </div>

    <div class="split-band reverse">
      <div class="prose-card">
        <h3>Why early move starvation happened, and how Batch 0 and Batch 1 cured it</h3>
        <p>
          In an earlier sweep, giving the agent a free move button caused <strong>fidgeting</strong>: it spent 85% of
          its turns shuffling jokers back and forth to harvest curiosity rewards without playing Balatro. We fixed
          fidgeting in two steps: a tiny 0.9% discount per 3-step joker move (<code>gamma = 0.997</code>) and an
          effective curiosity bonus <code>H_eff = (1 &minus; p_M) &middot; H_real</code> that rewards curiosity only on
          real turns, never on joker swaps.
        </p>
        <p>
          That math worked at 100M steps, but created a trap at 200M steps. Early in training (0 to 40M steps), the
          agent does not yet survive into late Antes or assemble strong <code>xMult</code> boards, so moving a joker
          gives zero immediate score payoff. Because <code>H_eff</code> reduces the curiosity bonus whenever move
          probability <code>p_M</code> is above zero, keeping <code>ent_coef</code> high for twice as long pushed
          <code>p_M</code> down to <code>0.0001</code> on copies <code>s2</code> and <code>s3</code> of the old 200M
          run. In on-policy RL (PPO), once an action's probability hits zero, the agent stops trying it and never
          discovers its late-game value.
        </p>
        <div class="callout">
          <strong>Result of <code>--ent-schedule-steps 100M</code>:</strong> Dropping <code>ent_coef</code> on the
          faster 100M clock lifted that downward pressure early enough for <strong>6 out of 6 seeds</strong> across
          Batch 0 and Batch 1 to wake up joker moves. Even Batch 1 copy <code>s1</code>, which stayed quiet through
          100M, woke up immediately once <code>ent_coef</code> reached <code>0.005</code> and climbed to <code>6.98</code>
          moves per game. Across 3,000 Batch 0 games, the copies hit the move cap only <strong>5 times total</strong>,
          held optimal joker order on <strong>75.1%</strong> of searched hands, and cut copy-to-copy win-rate spread
          from <code>8.98 pp</code> down to <code>2.60 pp</code> (and <code>1.13 pp</code> in Batch 1).
        </div>
      </div>
      <div class="prose-card">
        <h3>What the numbers prove about Batch 0</h3>
        <ul>
          <li><strong>New 3-copy project record:</strong> <code>39.90%</code> pooled win rate (<code>1,197</code> of
            <code>3,000</code> games; <code>s1 41.5%</code>, <code>s2 36.9%</code>, <code>s3 41.3%</code>).</li>
          <li><strong>Statistically real gain over every prior recipe:</strong>
            <ul>
              <li><code>+3.97 pp</code> over coupled <code>jm_silu_200m</code> (<code>35.93%</code>, deal-clustered
                95% CI <code>[+1.83, +6.20]</code> pp, sign test <code>p = 9.89e-5</code>).</li>
              <li><code>+8.23 pp</code> over <code>jm_silu_100m</code> (<code>31.67%</code>, CI
                <code>[+6.20, +10.37]</code> pp, <code>p = 4.71e-16</code>).</li>
              <li><code>+12.80 pp</code> over no-moves <code>v3_noao200m</code> (<code>27.10%</code>, CI
                <code>[+10.63, +15.03]</code> pp, <code>p = 2.16e-38</code>).</li>
            </ul>
          </li>
          <li><strong>Half as many order-lost blinds:</strong> Blinds lost after a hand that a better joker order would
            have beaten dropped from <code>74.7</code> per 1,000 games in coupled <code>jm_silu_200m</code> down to
            <strong><code>31.7</code></strong> in Batch 0 and <strong><code>37.7</code></strong> in Batch 1.</li>
          <li><strong>Strict gate passed 4 of 4 checks:</strong> Batch 0 cleared completeness, zero fidgeting, active
            moves (3 of 3 copies), and pooled win rate above <code>36.0%</code>, automatically triggering Batch 1.</li>
        </ul>
      </div>
    </div>

    <!-- VIZ 3: 9-SEED WAKEUP + ANIMATED JOKER RAIL -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>9-Seed Joker-Move Wake-Up Matrix &amp; Interactive Joker Rail</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Compare how 2 of 3 seeds flatlined in the old 200M run while all 6 seeds woke up under <code>ent100</code>, then watch how reordering moves <code>xMult</code> and <code>Blueprint</code> to beat a Boss Blind.</div>
        </div>
        <span class="viz-badge">Animated · 9 Real Training Trajectories + Balatro Scoring Rail</span>
      </div>
      <div id="viz-wakeup"></div>
    </div>
  </section>

  <!-- SECTION 3: WHAT DID NOT WORK - ENTROPY TUG-OF-WAR -->
  <section id="tug-of-war">
    <div class="section-head">
      <div>
        <div class="eyebrow">3 · What Did Not Work</div>
        <h2>The Entropy Tug-of-War: Curing Starvation Froze Macro Exploration</h2>
        <p class="section-sub">
          Fixing joker-move starvation raised our 3-seed average from 35.93% to 39.90%, yet none of the six new copies
          matched the 46.3% win rate of earlier copy <code>s1</code>, and Batch 1 (300M) slipped to 38.10%. Both
          surprises trace back to the same dial.
        </p>
      </div>
    </div>

    <div class="split-band">
      <figure class="art-frame">
        <img src="{tug_img}" alt="Editorial illustration of an antique brass balance scale on emerald felt weighing sparkling dice and booster packs against a chained padlock on crimson skip tokens">
        <figcaption>One curiosity dial (<code>ent_coef</code>) had to balance two opposite forces: keeping moves alive early while keeping shop exploration open late.</figcaption>
      </figure>

      <div class="prose-card">
        <h3>Two failures caused by flooring <code>ent_coef = 0.005</code> at 100M</h3>
        <p>
          <strong>Failure 1: Policy entropy fell 3&times; to 4.5&times; too low after 100M.</strong> On the 46.3%
          reference copy (<code>jm_silu_200m s1</code>), <code>ent_coef</code> decayed slowly across all 200M steps.
          Its policy entropy stayed healthy at <code>1.10</code> (100M), <code>0.78</code> (150M), and
          <code>0.47</code> (200M). On every <code>ent100</code> copy, hitting <code>0.005</code> at 100M collapsed
          entropy to <code>0.35</code> (100M), <code>0.17</code> (150M), <code>0.13</code> (200M), and
          <code>0.10</code> (300M). Once entropy drops near <code>0.10</code>, the AI picks its current favorite action
          almost deterministically and stops experimenting with better long-term shop lines.
        </p>
        <p>
          <strong>Failure 2: In Batch 1 (300M), a high learning rate collided with a frozen policy.</strong> Between
          100M and 200M steps, Batch 1's learning rate was still high (<code>1.22e-4</code> to <code>2.12e-4</code>,
          because it was stretched over 300M), while its policy entropy had already crashed to <code>0.13</code>.
          Applying large weight updates to a rigid policy causes <strong>KL churn</strong>: <code>approx_kl</code>
          (how sharply the policy shifts each update) jumped to <code>0.021</code> to <code>0.030</code>, nearly double
          Batch 0 and <code>jm_silu_200m s1</code>. Instead of discovering better strategies, those updates shook up the
          policy, pulling Batch 1 down to <code>32.70%</code> at 200M. Cooling <code>lr</code> from 200M to 300M
          recovered the win rate to <code>38.10%</code>, but the 100M extra steps only added <code>+1.03 pp</code> from
          250M (<code>37.07%</code>) to 300M (<code>38.10%</code>), and copy <code>s2</code> actually slipped from
          <code>39.2%</code> to <code>38.8%</code>.
        </p>
        <div class="callout warn">
          <strong>The core lesson in plain English:</strong> One scalar <code>ent_coef</code> was doing two jobs that
          pull in opposite directions. Starting at <code>0.030</code> pushed too hard against joker moves early;
          ending at <code>0.005</code> turned off curiosity too early for 200M and 300M shop learning.
        </div>
      </div>
    </div>

    <!-- VIZ 4: INTERACTIVE ENTROPY TUG-OF-WAR SANDBOX -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Interactive Sandbox: Feel the Entropy Tug-of-War</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Click any experiment preset or drag the sliders for <code>ent_start</code>, <code>ent_final</code>, and <code>ent_schedule_steps</code> to see how the balance shifts between early move starvation and late macro lock-in.</div>
        </div>
        <span class="viz-badge">Interactive Physics Beam · Calibrated to Observed Runs</span>
      </div>
      <div id="viz-tug-of-war"></div>
    </div>
  </section>

  <!-- SECTION 4: BALATRO SHOP PARADOX & REAL DEAL REPLAYS -->
  <section id="macro-replays">
    <div class="section-head">
      <div>
        <div class="eyebrow">4 · What Happened on the Balatro Board</div>
        <h2>The Shop Paradox: Better Joker Order, Worse Macro Economy</h2>
        <p class="section-sub">
          If you play Balatro, you already know that winning Ante 8 is not only about dragging Blueprint to the right.
          It is about visiting shops, scaling hand levels with Celestial packs, hunting strong jokers in Buffoon packs,
          and buying game-changing Vouchers instead of blindly skipping every Small and Big Blind.
        </p>
      </div>
    </div>

    <div class="split-band reverse">
      <div class="prose-card">
        <h3>Why 46.3% beat 39.9% and 38.1% despite worse joker ordering</h3>
        <p>
          Look at the V3_DEV evaluation logs and a clear paradox jumps off the screen. Both Batch 0 (<code>75.1%</code>
          best joker order) and Batch 1 (<code>74.8%</code>) ordered their jokers <strong>more accurately</strong> than
          the 46.3% reference copy <code>jm_silu_200m s1</code> (<code>72.0%</code>), and lost fewer blinds to ordering
          mistakes (<code>31.7</code> and <code>37.7</code> per 1,000 games vs <code>48</code>).
        </p>
        <p>
          Yet <code>s1</code> beat Batch 0 by <code>+4.8 pp</code> on matched seed <code>s1</code> and beat Batch 1 by
          <code>+7.6 pp</code>. Why? Because when entropy collapsed at 100M, all six <code>ent100</code> copies locked
          into a <strong>short-sighted Balatro habit</strong> that got worse the longer Batch 1 trained:
        </p>
        <ul>
          <li><strong>Too many blind skips:</strong> Batch 0 skipped <code>5.69</code> blinds per game and Batch 1
            crept up to <strong><code>5.92</code></strong> (rising from <code>4.92</code> at 100M to
            <code>5.57</code> at 200M to <code>5.92</code> at 300M), compared with only <strong><code>4.83</code></strong>
            on <code>s1</code>. Every skipped blind skips a shop, interest, and scaling triggers.</li>
          <li><strong>Far fewer booster packs:</strong> <code>s1</code> opened <strong><code>7.81</code></strong>
            packs per game (<code>5.75</code> Celestial and <code>2.03</code> Buffoon). Batch 0 fell from
            <code>7.10</code> (100M) down to <code>6.06</code> (200M), and Batch 1 fell all the way to
            <strong><code>5.50</code></strong> packs per game (<code>3.57</code> Celestial).</li>
          <li><strong>Fewer Vouchers, more impulse buys:</strong> <code>s1</code> redeemed <code>1.00</code> Voucher
            per game vs <code>0.71–0.72</code> on <code>ent100</code>, while <code>ent100</code> leaned harder on
            single shop Planets (<code>BuyAndUse 4.10–4.12/g</code> vs <code>3.31/g</code>).</li>
        </ul>
        <p>
          Step through the three real V3_DEV deals below to watch these exact differences decide Ante 6, 7, and 8 live.
        </p>
      </div>

      <figure class="art-frame">
        <img src="{shop_img}" alt="Split editorial diptych contrasting an abundant Balatro shop filled with celestial planets, foil booster packs, gilded vouchers, and gold coins against a closed dark shop counter piled with crimson skip tags">
        <figcaption>Left: healthy late-run entropy kept <code>s1</code> (46.3%) opening 7.81 packs and 1.00 voucher per game. Right: collapsed entropy locked Batch 1 (38.1%) into 5.92 blind skips and 5.50 packs per game.</figcaption>
      </figure>
    </div>

    <!-- VIZ 5: MACRO PARADOX + REAL DEAL REPLAY THEATRE -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Balatro Shop Macro Paradox &amp; Real V3_DEV Deal Replay Theatre</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Inspect the macro habit gap on top, then step ante-by-ante through three actual shared V3_DEV deals extracted straight from <code>results.json.gz</code>.</div>
        </div>
        <span class="viz-badge">Real Game Logs · Deals #1100823, #1100074, #1100815</span>
      </div>
      <div id="viz-macro-replay"></div>
    </div>
  </section>

  <!-- SECTION 5: COMPLETE RUN DIFFERENCES LEDGER -->
  <section id="ledger">
    <div class="section-head">
      <div>
        <div class="eyebrow">5 · Side-by-Side Comparison</div>
        <h2>What Worked, What Did Not, and What Differed Across the Three Runs</h2>
        <p class="section-sub">
          All three runs shared the exact same neural network (<code>--slot-act silu</code>), exact SiLU math, Rust
          simulator (<code>jackdaw 1.3.0</code>), reward function, and joker-move sub-step discounting
          (<code>gamma = 0.997, lambda = 0.95</code>). Only the training budget and schedule clocks changed.
        </p>
      </div>
    </div>

    <div class="grid-3">
      <div class="ledger-card">
        <span class="tag tag-gold">Prior: Coupled 200M (<code>jm_silu_200m</code>)</span>
        <h3>35.93% Pooled · Ceiling 46.3%</h3>
        <p><strong>Settings:</strong> 200M steps; <code>lr</code> and <code>ent_coef</code> (<code>0.030 &rarr; 0.005</code>) both decayed over 200M.</p>
        <p><strong>What worked:</strong> Copy <code>s1</code> escaped early move starvation and kept healthy entropy (<code>0.78 &rarr; 0.47</code>) through 200M, discovering pack-rich, voucher-rich Balatro play (<code>7.81</code> packs/g, <code>4.83</code> skips/g) to reach <strong>46.3%</strong>.</p>
        <p><strong>What failed:</strong> Keeping <code>ent_coef</code> near <code>0.030</code> twice as long starved <code>MoveJoker</code> down to <code>0.02</code> moves/g on <code>s2</code> (<code>31.1%</code>) and <code>s3</code> (<code>30.4%</code>), creating an unreliable <code>8.98 pp</code> spread.</p>
      </div>

      <div class="ledger-card">
        <span class="tag tag-win">Batch 0: Decoupled 200M (<code>ent100_200m</code>)</span>
        <h3>39.90% Pooled · New 3-Copy Record</h3>
        <p><strong>Settings:</strong> 200M steps; <code>lr</code> decayed over 200M, while <code>ent_coef</code> (<code>0.030 &rarr; 0.005</code>) finished at 100M.</p>
        <p><strong>What worked:</strong> All 3 of 3 copies unlocked moves cleanly by 30–50M (<code>5.38</code> moves/g, <code>5</code> cap hits in 3,000 games, <code>75.1%</code> best order), cutting copy spread to <code>2.60 pp</code> and beating every previous recipe across all seeds (<code>41.5% / 36.9% / 41.3%</code>).</p>
        <p><strong>What failed:</strong> Dropping <code>ent_coef</code> to <code>0.005</code> at 100M pulled entropy down to <code>0.14</code> by 200M, trimming packs (<code>6.06/g</code>) and vouchers (<code>0.72/g</code>) and capping every copy below <code>42%</code>.</p>
      </div>

      <div class="ledger-card">
        <span class="tag tag-warn">Batch 1: Decoupled 300M (<code>ent100_300m</code>)</span>
        <h3>38.10% Pooled · &minus;1.80 pp vs Batch 0</h3>
        <p><strong>Settings:</strong> 300M steps; <code>lr</code> decayed over 300M, while <code>ent_coef</code> (<code>0.030 &rarr; 0.005</code>) finished at 100M.</p>
        <p><strong>What worked:</strong> All 3 of 3 copies still unlocked moves (<code>s2</code> @ 30M, <code>s3</code> @ 40M, <code>s1</code> right after 100M), achieving the tightest seed variance yet (<code>1.13 pp</code>: <code>38.7% / 38.8% / 36.8%</code>) and almost zero Dagger accidents (<code>3</code> in 3,000 games).</p>
        <p><strong>What failed:</strong> High mid-run <code>lr</code> (<code>1.2–2.1e-4</code>) against collapsed entropy (<code>0.10–0.17</code>) doubled <code>approx_kl</code> (<code>0.021–0.030</code>) between 100M and 200M, pushing blind skips to <code>5.92/g</code> and packs down to <code>5.50/g</code>.</p>
      </div>
    </div>
  </section>

  <!-- SECTION 6: IMMEDIATE NEXT STEPS -->
  <section id="next-steps">
    <div class="section-head">
      <div>
        <div class="eyebrow">6 · What We Are Doing Next</div>
        <h2>Option A: Softer Early Curiosity, Higher Late Floor (<code>0.020 &rarr; 0.012</code>)</h2>
        <p class="section-sub">
          The project goal on Red Deck is a <strong>50.0%</strong> win rate across two consecutive multi-seed
          evaluations with zero loopholes. Once Red Deck clears 50% consistently, we unlock Blue Deck. We are now 10.1
          percentage points away on the 3-copy mean, and one seed already proved 46.3% is reachable with this exact
          network architecture.
        </p>
      </div>
    </div>

    <div class="split-band">
      <div class="prose-card">
        <h3>Why Option A solves both halves of the tug-of-war</h3>
        <p>
          We do not need new code, new scripts, or a Rust rebuild. The CLI flags already exist. Pre-registered in
          <code>notes/decisions/v3/jm_silu_ent_floor/prereg.md</code> (held until you approve a compute window and
          GPT-6.3-Astra reviews the launchers), <strong>Option A</strong> makes two surgical adjustments to the entropy
          endpoints across a 200M-step schedule:
        </p>
        <ol>
          <li><strong>Lower <code>--ent-coef</code> from <code>0.030</code> to <code>0.020</code>:</strong> Cuts the
            early <code>H_eff</code> penalty on <code>MoveJoker</code> by one third during steps 0 to 50M, so all three
            seeds wake up joker moves reliably without needing to crush entropy by 100M.</li>
          <li><strong>Raise <code>--ent-final</code> from <code>0.005</code> to <code>0.012</code> (over 200M):</strong>
            Holds late-run policy entropy in the <code>0.45</code> to <code>0.75</code> sweet spot where
            <code>jm_silu_200m s1</code> reached <code>46.3%</code>, keeping pack opening, voucher buying, and low
            blind-skipping alive all the way to 200M (and keeping <code>approx_kl</code> calm if gated to 300M).</li>
        </ol>
        <div class="callout">
          <strong>Strict decision gate for Option A:</strong> Batch 0 (3 &times; 200M, ~2 h 15 m on AC power) runs
          first. An optional 300M Batch 1 launches only if Batch 0 beats Batch 0's new record by at least
          <code>+2.1 pp</code> (<strong>&ge; 42.0%</strong> pooled V3_DEV), with 3 of 3 copies active on joker moves,
          zero fidgeting, and every copy at or above <code>30.0%</code>.
        </div>
        <p>
          <strong>Fallback (Option B):</strong> If Option A still shows any copy starving early, our backup is a
          two-phase warm-start from the three already-unlocked <code>jm_silu_100m</code> checkpoints with
          <code>ent_coef 0.015 &rarr; 0.008</code> and a fresh learning-rate decay.
        </p>
      </div>

      <figure class="art-frame">
        <img src="{road_img}" alt="Editorial vista of a crimson Red Deck card monolith rising along golden stepping stones over green felt hills toward a glowing golden archway with a sapphire Blue Deck shimmering beyond">
        <figcaption>Red Deck sits at 39.90% pooled (46.3% single-seed high). Reaching 50% consistently across two recipes unlocks Blue Deck.</figcaption>
      </figure>
    </div>

    <!-- VIZ 6: ROAD TO 50% -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Road to the 50% Red Deck Consistency Bar</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Track our v3 progress from 8.3% to 39.90% and compare how Option A and Option B aim to bridge the remaining gap to 50%.</div>
        </div>
        <span class="viz-badge">Interactive Roadmap · Option A vs Option B</span>
      </div>
      <div id="viz-next-steps"></div>
    </div>
  </section>

  <!-- SECTION 7: NOVICE RL GLOSSARY -->
  <section id="glossary">
    <div class="section-head">
      <div>
        <div class="eyebrow">7 · Plain-English Reference</div>
        <h2>Every RL Term Used Here, Translated Into Balatro</h2>
        <p class="section-sub">
          New to reinforcement learning? Bookmark this cheat sheet, or read the full interactive
          <a href="rl_primer.html">Balatro RL Primer</a>.
        </p>
      </div>
    </div>

    <div class="glossary-grid">
      <div class="gloss-card">
        <h4>Policy</h4>
        <p>The neural network's probability map over every legal button it can press right now.</p>
        <div class="balatro-map"><strong>In Balatro:</strong> Looking at your hand, jokers, cash, and shop, the policy might put 70% on opening the Celestial pack, 20% on rerolling, and 10% on leaving the shop.</div>
      </div>
      <div class="gloss-card">
        <h4>Policy Entropy &amp; <code>ent_coef</code></h4>
        <p>Entropy measures how spread out those probabilities are (high = curious, low = rigid). <code>ent_coef</code> is the bonus weight encouraging curiosity.</p>
        <div class="balatro-map"><strong>In Balatro:</strong> At entropy <code>0.78</code>, the AI still tests packs and vouchers. At <code>0.10</code>, it clicks its one memorized habit almost 100% of the time.</div>
      </div>
      <div class="gloss-card">
        <h4>Learning Rate (<code>lr</code>)</h4>
        <p>The step size PPO uses when adjusting network weights after each batch of experience.</p>
        <div class="balatro-map"><strong>In Balatro:</strong> High <code>lr</code> is big strategy pivots early in practice; low <code>lr</code> is fine-tuning play order once your build already works.</div>
      </div>
      <div class="gloss-card">
        <h4>KL Divergence (<code>approx_kl</code>)</h4>
        <p>Measures how abruptly the policy's action probabilities jumped in a single training update.</p>
        <div class="balatro-map"><strong>In Balatro:</strong> In Batch 1 (100M–200M), high <code>lr</code> hit a low-entropy policy and spiked <code>approx_kl</code> to <code>0.030</code>, shaking up good habits without discovering new ones.</div>
      </div>
      <div class="gloss-card">
        <h4>On-Policy RL (PPO) &amp; Starvation</h4>
        <p>PPO only learns from actions it actually tries. If an action's probability drops near zero, the agent stops sampling it and can never learn its payoff.</p>
        <div class="balatro-map"><strong>In Balatro:</strong> Moving jokers does not help in Ante 1 with one plain joker. If <code>P(MoveJoker)</code> hits <code>0.0001</code> before Ante 6 combos exist, the AI forgets the button exists.</div>
      </div>
      <div class="gloss-card">
        <h4>Sub-step Discounting &amp; <code>H_eff</code></h4>
        <p>Each 3-step joker move multiplies future value by <code>0.997</code> (~0.9% cost), and curiosity applies only to real turns (<code>1 &minus; p_M</code>).</p>
        <div class="balatro-map"><strong>In Balatro:</strong> Worth paying when sliding <code>Blueprint</code> next to <code>Cavendish</code> wins a Boss Blind, but unprofitable to fidget back and forth for free.</div>
      </div>
      <div class="gloss-card">
        <h4>Local Optimum</h4>
        <p>A "pretty good" strategy that feels safe locally, so small tweaks cannot easily escape it to reach a much stronger strategy.</p>
        <div class="balatro-map"><strong>In Balatro:</strong> Skipping 6 blinds and buying cheap shop Planets wins ~38% of runs, trapping low-entropy agents below the 46%+ pack-and-voucher ceiling.</div>
      </div>
      <div class="gloss-card">
        <h4>Training Seed vs Game Seed</h4>
        <p>A training seed is one independent AI student (<code>s1, s2, s3</code>). A game seed is one Balatro deal (deck order, shops, Boss Blinds).</p>
        <div class="balatro-map"><strong>In Balatro:</strong> Every recipe trains 3 students from scratch and scores all 3 on the same 1,000 held-out <code>V3_DEV</code> deals (3,000 games total).</div>
      </div>
      <div class="gloss-card">
        <h4>Wilson 95% CI &amp; Paired Sign Test</h4>
        <p>Statistical bounds showing how uncertain a win rate is, and whether one recipe beat another on the exact same shared deals.</p>
        <div class="balatro-map"><strong>In Balatro:</strong> Comparing two agents on the same 1,000 deals removes luck-of-the-draw noise so even a <code>+3.97 pp</code> gain is sharply measurable.</div>
      </div>
    </div>
  </section>

  <footer class="page-foot">
    <div>Source data: <code>notes/decisions/v3/jm_silu_ent100/explainer_data.json</code> &middot; Readout: <code>notes/decisions/v3/jm_silu_ent100/readout.md</code></div>
    <div><a href="index.html">All project pages</a> &middot; <a href="results_dashboard.html">Results dashboard</a> &middot; <a href="lab_notebook.html#v3-jm-silu-ent100">Lab notebook entry 85</a> &middot; <a href="rl_primer.html">RL primer</a></div>
  </footer>
</main>

<script>
window.ENT100_DATA = {data_text};
</script>
<script>
{viz_js}
</script>
<script>
(function() {{
  const root = document.documentElement;
  const btn = document.getElementById("theme-toggle");
  function syncLabel() {{
    const isDark = root.getAttribute("data-theme") === "dark" ||
      (!root.getAttribute("data-theme") && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches);
    if (btn) btn.textContent = isDark ? "Light Felt" : "Dark Felt";
  }}
  if (btn) {{
    btn.addEventListener("click", function() {{
      const cur = root.getAttribute("data-theme");
      const preferDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      const next = cur ? (cur === "dark" ? "light" : "dark") : (preferDark ? "light" : "dark");
      root.setAttribute("data-theme", next);
      syncLabel();
    }});
  }}
  syncLabel();
  if (typeof window.initEnt100Viz === "function" && window.ENT100_DATA) {{
    window.initEnt100Viz(window.ENT100_DATA);
  }}
}})();
</script>
</body>
</html>
"""


def main() -> None:
    OUT_HTML.write_text(build_html(inline_images=False), encoding="utf-8")
    PREVIEW_HTML.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_HTML.write_text(build_html(inline_images=True), encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")
    print(f"Wrote {PREVIEW_HTML} ({PREVIEW_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
