"""Build the upgraded, full-width MacBook interactive HTML RL Primer (site/rl_primer.html).

Combines:
- All 13 teaching sections (§0–§12) of the Balatro RL Primer, updated with Dec 2026 project bridges
- 4 bespoke Nano Banana editorial illustrations (site/assets/primer/*.jpg)
- 6 interactive, slider/button-controlled animated RL modules built by GPT-6.3-Astra
  (site/assets/primer/primer_viz.css & primer_viz.js)

Usage:
    .venvs/py-j130-fast/bin/python scripts/build_rl_primer_html.py
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "site/assets/primer"
OUT_HTML = ROOT / "site/rl_primer.html"
PREVIEW_HTML = Path(
    "/Users/garfield007/.t3/userdata/providers/antigravity/"
    "ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/"
    "brain/34704106-8d6b-4f57-ab7a-b732066877ef/scratch/rl_primer_preview.html"
)


def build_html(abs_images: bool = False) -> str:
    viz_css = (ASSETS / "primer_viz.css").read_text(encoding="utf-8")
    viz_js = (ASSETS / "primer_viz.js").read_text(encoding="utf-8")

    def img_src(filename: str) -> str:
        if abs_images:
            return str(ASSETS / filename)
        return f"assets/primer/{filename}"

    hero_img = img_src("primer_hero_loop.jpg")
    explore_img = img_src("primer_explore_exploit.jpg")
    hack_img = img_src("primer_reward_hacking.jpg")
    credit_img = img_src("primer_credit_assignment.jpg")

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Balatro RL Primer: Interactive Visual Guide</title>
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
pre {{
  background: var(--ink-code);
  color: #e7f0ea;
  font-family: var(--font-mono);
  font-size: 0.85rem;
  line-height: 1.55;
  padding: 20px 22px;
  border-radius: 14px;
  overflow-x: auto;
  margin: 0;
  border: 1px solid var(--line);
}}
pre code {{ background: none; padding: 0; color: inherit; font-size: inherit; }}
.k {{ color: #8fd9b0; }} .c {{ color: #9aa79f; font-style: italic; }} .s {{ color: #f0c977; }}

/* Full-width MacBook layout */
.shell {{
  width: 100%;
  max-width: min(96vw, 1680px);
  margin: 0 auto;
  padding: 0 24px 96px;
}}

/* Sticky top navigation */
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
  gap: 14px;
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
  gap: 4px;
  flex-wrap: wrap;
}}
.nav-links a {{
  font-family: var(--font-display);
  font-size: 0.8rem;
  font-weight: 600;
  letter-spacing: 0.03em;
  text-decoration: none;
  color: var(--muted);
  padding: 5px 9px;
  border-radius: 6px;
  transition: background 150ms ease, color 150ms ease;
}}
.nav-links a:hover {{ background: var(--felt-soft); color: var(--felt); }}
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
h1 {{ font-size: clamp(2.2rem, 3.6vw, 3.5rem); font-weight: 700; letter-spacing: -0.015em; }}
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
  max-width: 74ch;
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
.toc-card {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 16px 20px;
  margin-top: 18px;
  box-shadow: var(--shadow);
}}
.toc-card ol {{
  margin: 8px 0 0;
  padding-left: 1.3rem;
  columns: 3;
  column-gap: 24px;
  font-size: 0.92rem;
}}
.toc-card li {{ break-inside: avoid; margin: 3px 0; }}

/* Editorial artwork frame */
.art-frame {{
  margin: 0;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 16px;
  overflow: hidden;
  box-shadow: var(--shadow);
}}
.art-frame img {{ width: 100%; height: auto; display: block; }}
.art-frame figcaption {{
  padding: 10px 16px;
  font-size: 0.85rem;
  color: var(--muted);
  border-top: 1px solid var(--line);
  background: var(--panel-alt);
}}

/* Split bands & cards */
.split-band {{
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.12fr);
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
.prose-card p {{ max-width: 68ch; }}

.eq {{
  font-family: var(--font-mono);
  background: var(--panel-alt);
  border: 1px solid var(--line);
  border-left: 4px solid var(--felt);
  padding: 14px 18px;
  border-radius: 10px;
  font-size: 1.05rem;
  overflow-x: auto;
  margin: 14px 0;
}}
.callout {{
  border-radius: 12px;
  padding: 16px 20px;
  margin: 16px 0;
  border-left: 4px solid var(--felt);
  background: var(--felt-soft);
}}
.callout.gold {{ border-left-color: var(--gold); background: var(--gold-soft); }}
.callout.warn {{ border-left-color: var(--chip); background: var(--chip-soft); }}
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

/* Grids & tables */
.grid-3 {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin-top: 20px;
}}
.grid-5 {{
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 16px;
  margin-top: 20px;
}}
.card {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 18px 20px;
  box-shadow: var(--shadow);
}}
.card h4 {{ margin-top: 0; font-size: 1.04rem; }}
.card .tag {{
  display: inline-block;
  font-family: var(--font-display);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.09em;
  text-transform: uppercase;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--felt-soft);
  color: var(--felt);
  margin-bottom: 8px;
}}
.card p {{ font-size: 0.93rem; margin: 7px 0; }}

.table-wrap {{
  width: 100%;
  overflow-x: auto;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  box-shadow: var(--shadow);
  margin-top: 18px;
}}
table {{ width: 100%; border-collapse: collapse; font-size: 0.92rem; }}
th, td {{ padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--line); vertical-align: top; }}
th {{
  font-family: var(--font-display);
  font-size: 0.8rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
  background: var(--panel-alt);
}}
tr:last-child td {{ border-bottom: none; }}
td.term {{ font-weight: 600; white-space: nowrap; }}
td.bal {{ background: color-mix(in srgb, var(--felt-soft) 55%, var(--panel)); }}

.pipeline-steps {{
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 12px;
  margin-top: 20px;
}}
.pstep {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-top: 3px solid var(--felt);
  border-radius: 12px;
  padding: 14px 14px;
  box-shadow: var(--shadow);
}}
.pstep.loop {{ border-top-color: var(--gold); background: color-mix(in srgb, var(--gold-soft) 35%, var(--panel)); }}
.pstep .pnum {{ font-family: var(--font-display); font-size: 0.75rem; font-weight: 700; color: var(--felt); letter-spacing: 0.08em; text-transform: uppercase; }}
.pstep h4 {{ margin: 4px 0 6px; font-size: 0.98rem; }}
.pstep p {{ font-size: 0.86rem; color: var(--muted); margin: 0; }}

.levels {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
  margin-top: 18px;
}}
.level {{
  display: grid;
  grid-template-columns: 52px 1fr;
  gap: 14px;
  align-items: start;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 18px;
  box-shadow: var(--shadow);
}}
.level .n {{
  font-family: var(--font-display);
  font-size: 2rem;
  font-weight: 700;
  color: var(--felt);
  line-height: 1;
}}

.gloss-grid {{
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
  margin-top: 18px;
}}
.gloss-item {{
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 12px;
  padding: 14px 16px;
}}
.gloss-item dt {{ font-family: var(--font-display); font-weight: 700; color: var(--felt); margin-bottom: 4px; }}
.gloss-item dd {{ margin: 0; font-size: 0.92rem; }}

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

@media (max-width: 1280px) {{
  .grid-5 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
  .pipeline-steps {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }}
}}
@media (max-width: 1080px) {{
  .hero, .split-band, .split-band.reverse {{ grid-template-columns: 1fr; }}
  .toc-card ol {{ columns: 2; }}
  .grid-3, .grid-5, .levels, .gloss-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
}}
@media (max-width: 680px) {{
  .topbar {{ position: static; }}
  .shell {{ padding: 0 14px 64px; }}
  .topbar-inner {{ padding: 10px 14px; }}
  .toc-card ol {{ columns: 1; }}
  .grid-3, .grid-5, .levels, .gloss-grid, .pipeline-steps {{ grid-template-columns: 1fr; }}
  .viz-stage {{ padding: 14px; }}
}}

/* Astra animated primer widgets */
{viz_css}
</style>
</head>
<body>

<nav class="topbar" aria-label="Primer navigation">
  <div class="topbar-inner">
    <div class="brand"><span class="brand-dot"></span>Balatro RL · Interactive Primer</div>
    <div class="nav-links">
      <a href="#s0">Start</a>
      <a href="#s1">Loop</a>
      <a href="#s2">Values &amp; &gamma;</a>
      <a href="#s3">Explore</a>
      <a href="#s4">Algorithms &amp; PPO</a>
      <a href="#s5">Rewards</a>
      <a href="#s6">Why Balatro Is Hard</a>
      <a href="#s7">Gymnasium</a>
      <a href="#s8">Pipeline</a>
      <a href="#s10">Glossary</a>
      <a href="#s12">Project Map</a>
    </div>
    <button class="theme-btn" id="theme-toggle" type="button">Toggle Theme</button>
  </div>
</nav>

<main class="shell">

  <!-- HERO -->
  <header class="hero">
    <div class="hero-copy">
      <div class="eyebrow">Balatro RL · Interactive Visual Primer</div>
      <h1>Reinforcement Learning, Through the Lens of Balatro</h1>
      <p class="lede">
        A from-zero guide to reinforcement learning for someone who plays Balatro and wants to understand how an AI
        learns to beat Ante 8 from scratch. Every idea is explained once in plain language, paired with an interactive
        animation, and mapped straight onto a run: an eight-card hand, a shop, a joker rail, and a Boss Blind.
      </p>
      <div class="hero-meta">
        <span class="pill">6 Interactive Animations (Slider &amp; Button Driven)</span>
        <span class="pill">4 Custom Felt-Table Illustrations</span>
        <span class="pill">Updated Dec 2026 · Links to Live v3 Experiments</span>
      </div>
      <nav class="toc-card" aria-label="Table of contents">
        <div class="eyebrow">Chapters</div>
        <ol>
          <li><a href="#s0">0. The one-paragraph version</a></li>
          <li><a href="#s1">1. The core loop and its pieces</a></li>
          <li><a href="#s2">2. Policies, values, and Bellman</a></li>
          <li><a href="#s3">3. Exploration vs exploitation</a></li>
          <li><a href="#s4">4. Algorithm families &amp; PPO</a></li>
          <li><a href="#s5">5. Reward design &amp; hacking</a></li>
          <li><a href="#s6">6. Why Balatro is hard</a></li>
          <li><a href="#s7">7. The Gymnasium interface</a></li>
          <li><a href="#s8">8. A training pipeline</a></li>
          <li><a href="#s9">9. Libraries you touch</a></li>
          <li><a href="#s10">10. Glossary</a></li>
          <li><a href="#s11">11. Free reading list</a></li>
          <li><a href="#s12">12. Balatro project map &amp; levels</a></li>
        </ol>
      </nav>
    </div>
    <figure class="art-frame">
      <img src="{hero_img}" alt="Editorial illustration of an emerald casino felt card table with a luminous golden circular loop connecting a fanned hand of playing cards, a gilded merchant stall, and crimson poker chip stacks">
      <figcaption>Every Balatro run is a closed loop: observe the board, pick one action, collect chips or shop upgrades, and learn from hundreds of turns at a time.</figcaption>
    </figure>
  </header>

  <!-- SECTION 0 -->
  <section id="s0">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 0 · The Big Picture</div>
        <h2>The One-Paragraph Version</h2>
      </div>
    </div>
    <div class="prose-card" style="margin-top:18px;">
      <p style="max-width:none;font-size:1.06rem;">
        Reinforcement learning (RL) is about an <strong>agent</strong> that repeatedly observes a
        <strong>state</strong>, picks an <strong>action</strong>, receives a <strong>reward</strong>, and lands in a
        new state. The agent's goal is to learn a <strong>policy</strong> (a rule for choosing actions) that maximises
        the total reward it collects over time. Nobody tells the agent the right move. It discovers good behaviour by
        trying things and noticing what leads to reward. That trial-and-error, delayed-feedback structure is exactly
        what a Balatro run looks like: hundreds of small decisions, and only much later do you learn whether the run
        beat Ante 8 or died in Ante 6.
      </p>
    </div>
  </section>

  <!-- SECTION 1: THE CORE LOOP -->
  <section id="s1">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 1 · Foundations</div>
        <h2>The Core Loop and Its Pieces</h2>
        <p class="section-sub">
          Everything in RL is a variation on one loop. The agent sees the state, acts, and the environment answers with
          a reward and the next state. Step through a real 5-turn Balatro sequence below to watch the loop fire.
        </p>
      </div>
    </div>

    <!-- PVIZ 1: ANIMATED LOOP -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Interactive Agent &harr; Balatro Loop Simulator</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Use Play or the Turn Slider (Turns 1 to 5) to watch data packets travel around the RL loop and update the live Balatro hand, chips, and <code>(s, a, r, s')</code> tuple.</div>
        </div>
        <span class="viz-badge">Animated Loop · Slider &amp; Step Controls</span>
      </div>
      <div id="pviz-loop"></div>
    </div>

    <div class="table-wrap">
      <table>
        <thead><tr><th>Term</th><th>Generic meaning</th><th>In Balatro</th></tr></thead>
        <tbody>
          <tr><td class="term">Environment</td><td>The world the agent acts in. Takes an action, returns a new state and a reward.</td><td class="bal">The game itself, or our fast Rust simulator (<code>jackdaw 1.3.0</code>).</td></tr>
          <tr><td class="term">Agent</td><td>The decision-maker we train.</td><td class="bal">The neural network deciding what to play, discard, buy, skip, or reorder.</td></tr>
          <tr><td class="term">State <code>s</code></td><td>Everything about the world right now.</td><td class="bal">Hand, deck composition, jokers and their order, consumables, cash, ante and blind, chip target, chips so far, hands and discards left, hand levels, vouchers, deck type, stake, shop contents.</td></tr>
          <tr><td class="term">Observation <code>o</code></td><td>What the agent actually sees; may be less than the full state.</td><td class="bal">A numeric encoding of public game info. The agent cannot see the draw pile order or face-down cards, so Balatro is <strong>partially observable</strong>.</td></tr>
          <tr><td class="term">Action <code>a</code></td><td>One decision.</td><td class="bal">"Play these 1–5 cards", "Discard these", "Buy joker in slot 2", "Sell joker 3", "Use Tarot on cards X,Y", "Reroll", "Skip blind", "Reorder jokers".</td></tr>
          <tr><td class="term">Reward <code>r</code></td><td>A scalar number after each action. The only feedback the agent gets.</td><td class="bal">You choose it. Naive: +1 for winning the run, 0 otherwise. Better options in Section 5.</td></tr>
          <tr><td class="term">Episode</td><td>One complete game from start to a terminal state.</td><td class="bal">One full run from Ante 1 Small Blind to win (Ante 8 Boss beaten) or loss.</td></tr>
          <tr><td class="term">Timestep <code>t</code></td><td>One turn of the loop.</td><td class="bal">One decision. A full Balatro run takes roughly 120 to 400 decisions.</td></tr>
          <tr><td class="term">Trajectory</td><td>The sequence <code>s&#8320;, a&#8320;, r&#8320;, s&#8321;, ...</code></td><td class="bal">One recorded Balatro run.</td></tr>
          <tr><td class="term">Return <code>G&#8348;</code></td><td>Total (discounted) reward from step <code>t</code> onward.</td><td class="bal">"How well does the rest of this run go from here?"</td></tr>
          <tr><td class="term">Dynamics</td><td>How <code>s&#8348;&#8330;&#8321;</code> follows from <code>(s&#8348;, a&#8348;)</code>; often random.</td><td class="bal">Card draws, shop rolls, Boss Blind selection, Wheel of Fortune flips.</td></tr>
        </tbody>
      </table>
    </div>

    <div class="prose-card" style="margin-top:18px;">
      <h3>The Markov assumption</h3>
      <p style="max-width:none;">
        RL theory assumes the current state contains everything needed to predict the future, so history does not
        matter beyond what is in <code>s&#8348;</code>. A Balatro observation that includes deck composition, jokers,
        money, and blind info is <em>nearly</em> Markov. An observation that only encodes the eight cards in hand is
        not: the agent could not reason about what cards remain in the draw pile.
      </p>
    </div>
  </section>

  <!-- SECTION 2: POLICIES, VALUES, BELLMAN -->
  <section id="s2">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 2 · The Math of Value</div>
        <h2>Policies, Values, Bellman, and the Discount Factor &gamma;</h2>
        <p class="section-sub">
          Every actor-critic agent learns two things side by side: what to click (the policy) and how promising the
          current board looks (the value).
        </p>
      </div>
    </div>

    <div class="grid-3">
      <div class="prose-card">
        <h3>Policy <code>&pi;(a | s)</code></h3>
        <p>
          A policy maps a game state to probabilities over every legal action. It <em>is</em> the agent's behaviour. A
          <strong>deterministic</strong> policy always picks the highest-probability move (used at evaluation). A
          <strong>stochastic</strong> policy samples from those probabilities (used during training to explore).
        </p>
      </div>
      <div class="prose-card">
        <h3>Value <code>V(s)</code> &amp; <code>Q(s, a)</code></h3>
        <p>
          <code>V(s)</code> is the expected return from state <code>s</code>: Ante 4 with Blueprint + Baron and 10
          Kings has high value; Ante 4 with three weak flat-chip jokers is nearly dead. <code>Q(s, a)</code> asks how
          good one specific action is right now. The difference <code>A = Q(s, a) &minus; V(s)</code> is the
          <strong>advantage</strong>.
        </p>
      </div>
      <div class="prose-card">
        <h3>The Bellman Equation &amp; &gamma;</h3>
        <div class="eq">V(s) = E[ r + &gamma; &middot; V(s') ]</div>
        <p>
          The value of now equals immediate reward plus discounted future value. A reward <code>k</code> decisions away
          is weighted by <code>&gamma;<sup>k</sup></code>, giving an effective horizon of roughly
          <code>1 / (1 &minus; &gamma;)</code> steps.
        </p>
      </div>
    </div>

    <!-- PVIZ 2: POLICY/VALUE/Q + GAMMA HORIZON -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Interactive Policy / Value / Advantage Board &amp; Discount Factor (&gamma;) Explorer</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Left: drag the curiosity temperature slider to shift <code>&pi;(a|s)</code> between greedy and exploratory play and watch <code>V(s)</code> and Advantage update. Right: drag <code>&gamma;</code> to see how far ahead the agent sees across a Balatro run.</div>
        </div>
        <span class="viz-badge">Dual Interactive Lab · Live Softmax + &gamma; Curve</span>
      </div>
      <div id="pviz-bellman"></div>
    </div>

    <div class="prose-card" style="margin-top:18px;">
      <h3>What "learning" actually means</h3>
      <p style="max-width:none;">
        You have a neural network with weights <code>&theta;</code> that outputs a policy, a value estimate, or both.
        Training means: run the policy in Balatro to collect experience, then nudge <code>&theta;</code> by gradient
        descent so actions with positive advantage become more likely and <code>V(s)</code> better matches real run
        outcomes. Repeat for tens to hundreds of millions of turns.
      </p>
    </div>
  </section>

  <!-- SECTION 3: EXPLORATION VS EXPLOITATION -->
  <section id="s3">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 3 · Discovery vs Habit</div>
        <h2>Exploration vs Exploitation</h2>
        <p class="section-sub">
          If the agent always clicks what currently looks safest (<strong>exploit</strong>), it gets trapped in a
          mediocre habit. If it always tries random buttons (<strong>explore</strong>), it wastes cash and dies early.
        </p>
      </div>
    </div>

    <div class="split-band">
      <figure class="art-frame">
        <img src="{explore_img}" alt="Editorial illustration on emerald felt showing a brass compass at a fork where a short cobblestone path ends at two plain cards while a starlit path leads upward to a constellation of golden cards and jokers">
        <figcaption>A local optimum feels comfortable early (playing Pairs beats Ante 1–2), while stronger builds (Flushes, xMult engines, booster packs) take early shop exploration to discover.</figcaption>
      </figure>

      <div class="prose-card">
        <h3>Three ways RL agents stay curious</h3>
        <ul>
          <li><strong>&epsilon;-greedy:</strong> With probability <code>&epsilon;</code> pick a random legal action;
            otherwise take the highest-Q action. Decay <code>&epsilon;</code> over training. Standard in DQN.</li>
          <li><strong>Entropy bonus (<code>ent_coef</code>):</strong> Add a bonus for keeping the action distribution
            spread out rather than collapsing to 100% on one button. Built directly into PPO.</li>
          <li><strong>Curiosity bonuses:</strong> Reward visiting unfamiliar states when external game rewards are
            extremely rare.</li>
        </ul>
        <div class="callout gold">
          <strong>Live in this project (Dec 2026):</strong> Our latest campaign
          (<a href="v3_jm_silu_ent100_explainer.html">Entry 85 interactive explainer</a>) proved how sensitive Balatro
          is to <code>ent_coef</code>. Keeping <code>ent_coef</code> high too long starved joker reordering early, yet
          dropping it to <code>0.005</code> at 100M froze policy entropy at <code>0.10–0.14</code> and trapped our 300M
          run in a blind-skipping, low-pack local optimum (<code>38.10%</code> vs <code>46.3%</code> ceiling).
        </div>
      </div>
    </div>

    <!-- PVIZ 3: EXPLORATION VS EXPLOITATION PLAYGROUND -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Interactive Exploration Playground: Escaping the "Safe Pairs" Trap</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Switch between Exploit Only, &epsilon;-Greedy, and PPO Entropy Bonus, then press Play or drag the Training Runs slider (0 to 200 runs) to see which learner discovers the winning xMult + Flush build.</div>
        </div>
        <span class="viz-badge">Animated Learning Curve · Strategy &amp; Entropy Gauges</span>
      </div>
      <div id="pviz-explore"></div>
    </div>
  </section>

  <!-- SECTION 4: ALGORITHM FAMILIES & PPO -->
  <section id="s4">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 4 · The Toolbox</div>
        <h2>The Main Families of Algorithms (and How PPO Works)</h2>
        <p class="section-sub">
          You do not write RL algorithms from scratch; battle-tested libraries exist. Understanding the five families
          explains why our project uses MaskablePPO on a fast native Rust simulator.
        </p>
      </div>
    </div>

    <div class="grid-5">
      <div class="card"><span class="tag">Value-based</span><h4>Q-learning, DQN</h4><p>Learn <code>Q(s,a)</code> with a network and take the highest-Q move. <strong>Off-policy</strong> (reuses a replay buffer), sample-efficient, but awkward once thousands of shop and reorder actions appear.</p></div>
      <div class="card"><span class="tag">Policy gradient</span><h4>A2C, PPO</h4><p>Pairs an <strong>actor</strong> (policy) with a <strong>critic</strong> (value). <strong>PPO</strong> clips reckless policy jumps, supports action masking cleanly, and is <strong>on-policy</strong> (needs a fast simulator). Our project's default.</p></div>
      <div class="card"><span class="tag">Search</span><h4>MCTS, AlphaZero</h4><p>Simulates futures in a copyable engine. Natural inside one blind where deck composition is known; harder across hidden shop seeds.</p></div>
      <div class="card"><span class="tag">Imitation</span><h4>Behaviour cloning</h4><p>Supervised learning from recorded human or bot games. Not RL, but a strong warm start when random agents lose at Ante 1.</p></div>
      <div class="card"><span class="tag">No training</span><h4>LLM agents</h4><p>Read text state, output a move. Strong at high-level themes, weak at exact scoring math and 400-turn planning.</p></div>
    </div>

    <!-- PVIZ 4: PPO CLIPPING + ALGORITHM MAP -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Interactive PPO Clipping Guardrail &amp; Algorithm Family Map</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Left: drag Advantage <code>A</code>, Policy Ratio <code>r</code>, and <code>clip_range &epsilon;</code> to see how PPO blocks oversized weight updates from destabilizing training. Right: click any algorithm to inspect its Balatro trade-offs.</div>
        </div>
        <span class="viz-badge">Interactive PPO Objective + Algorithm Map</span>
      </div>
      <div id="pviz-ppo"></div>
    </div>

    <div class="table-wrap">
      <table>
        <thead><tr><th>Family</th><th>Action space</th><th>Needs fast env?</th><th>Sample efficiency</th><th>Stability</th><th>Typical Balatro use</th></tr></thead>
        <tbody>
          <tr><td class="term">DQN</td><td>Small, discrete, fixed</td><td>Medium</td><td>High</td><td>Medium</td><td>Play/discard subproblem</td></tr>
          <tr><td class="term">PPO</td><td>Any; masking easy</td><td><strong>Yes</strong></td><td>Low</td><td>High</td><td>Default for the full game</td></tr>
          <tr><td class="term">MCTS / AlphaZero</td><td>Any, needs simulator</td><td>Needs copyable simulator</td><td>-</td><td>High</td><td>Hand play within a blind</td></tr>
          <tr><td class="term">Behaviour cloning</td><td>Any</td><td>No</td><td>Very high</td><td>High</td><td>Warm start / baseline</td></tr>
          <tr><td class="term">LLM agent</td><td>Text</td><td>No</td><td>n/a</td><td>n/a</td><td>Benchmark; shop strategy</td></tr>
        </tbody>
      </table>
    </div>

    <div class="prose-card" style="margin-top:18px;">
      <p style="max-width:none;">
        <strong>PPO knobs you will see in every config:</strong> <code>learning_rate</code> (step size),
        <code>n_steps</code> (rollout length), <code>batch_size</code>, <code>n_epochs</code>, <code>gamma</code>
        (discount factor), <code>gae_lambda</code> (advantage smoothing), <code>clip_range</code> (policy jump cap),
        and <code>ent_coef</code> (curiosity bonus).
      </p>
    </div>
  </section>

  <!-- SECTION 5: REWARD DESIGN -->
  <section id="s5">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 5 · Incentives</div>
        <h2>Reward Design, Reward Hacking, and Credit Assignment</h2>
        <p class="section-sub">
          The reward is the only scoreboard the agent ever sees. A flawed reward builds a flawed player even when the
          neural network and algorithm are spotless.
        </p>
      </div>
    </div>

    <div class="split-band reverse">
      <div class="prose-card">
        <h3>Why reward hacking happens in Balatro</h3>
        <p>
          If you give <strong>+1 only for winning Ante 8</strong> (a <em>sparse</em> reward), a brand-new network loses
          thousands of runs in Ante 1 and receives zero feedback on what went slightly better. Adding intermediate
          milestones (<em>reward shaping</em>) helps learning start, but every extra term can be exploited.
        </p>
        <ul>
          <li>Reward chips per hand, and the agent slams quick Pairs right now instead of discarding toward a winning Flush.</li>
          <li>Reward ending cash, and the agent hoards $120 in Ante 6 while dying to the Boss Blind with empty joker slots.</li>
          <li>Reward replayed blinds, and the agent buys Hieroglyph to farm extra blinds instead of winning (a real loophole we caught in Ablation A!).</li>
          <li>Give free curiosity on joker swaps, and the agent fidgets jokers back and forth 85% of the game (fixed via <code>gamma = 0.997</code> sub-step discounting and <code>H_eff</code>).</li>
        </ul>
        <div class="callout">
          <strong>Our project rule:</strong> Keep reward strictly tied to real blind/ante progress (never strategy tips
          like "buy xMult" or "save cash"). <strong>Potential-based shaping</strong>
          (<code>F = &gamma;&Phi;(s') &minus; &Phi;(s)</code>) is mathematically safe because it never changes which
          policy is optimal.
        </div>
      </div>

      <figure class="art-frame">
        <img src="{hack_img}" alt="Playful vintage editorial illustration on emerald felt showing a mechanical jester hugging a huge pile of gold coins while ignoring a looming crimson Boss Blind storm cloud behind it">
        <figcaption>Reward hacking in one frame: reward gold hoarding, and the agent happily dies to the Boss Blind rich.</figcaption>
      </figure>
    </div>

    <!-- PVIZ 5: SPARSE VS SHAPED TIMELINE & CREDIT ASSIGNMENT -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Animated Reward Timeline &amp; Credit Assignment Visualizer</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Switch between Sparse (+1 win only), Naive Shaped (Reward Hacking), and Clean Progress (v3 style), then play or scrub through 400 decisions across Antes 1 to 8.</div>
        </div>
        <span class="viz-badge">Animated 400-Decision Run · Credit Assignment Arcs</span>
      </div>
      <div id="pviz-reward"></div>
    </div>

    <div class="split-band" style="margin-top:24px;">
      <figure class="art-frame">
        <img src="{credit_img}" alt="Widescreen emerald felt panorama of eight terraced hills with a glowing golden thread arcing from a booster pack card on hill 3 to a golden victory crown atop hill 8">
        <figcaption>Credit assignment: connecting one Ante 3 shop buy to an Ante 8 Boss victory ~200 decisions later requires high &gamma;, a strong critic, and millions of episodes.</figcaption>
      </figure>
      <div class="prose-card">
        <h3>The credit assignment problem</h3>
        <p>
          When a Balatro run dies at the Ante 6 Boss Blind, which of the 250 previous decisions caused the loss? Often
          the real mistake happened 150 steps earlier in an Ante 3 shop: skipping a blind, passing on a scaling joker,
          or ignoring Celestial packs.
        </p>
        <p>
          Assigning credit across hundreds of noisy draws is why RL needs high <code>&gamma;</code> (<code>0.99</code>),
          a well-trained critic <code>V(s)</code>, Generalised Advantage Estimation (<code>gae_lambda = 0.95</code>),
          and millions of fresh deals so true causal patterns rise above luck of the draw.
        </p>
      </div>
    </div>
  </section>

  <!-- SECTION 6: WHY BALATRO IS HARD -->
  <section id="s6">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 6 · Game Complexity</div>
        <h2>Why Balatro Specifically Is Hard for RL</h2>
        <p class="section-sub">
          From an 8-card hand, playing or discarding 1 to 5 cards gives 218 subsets &times; 2 = 436 actions before you
          even enter the shop, open packs, target Tarots, or reorder jokers.
        </p>
      </div>
    </div>

    <!-- PVIZ 6: COMBINATORIAL ACTION SPACE + LIVE ACTION MASKING -->
    <div class="viz-stage">
      <div class="viz-stage-head">
        <div>
          <h3>Combinatorial Hand-Size Explorer &amp; Live <code>MaskablePPO</code> Action-Mask Visualizer</h3>
          <div class="section-sub" style="margin-top:4px;font-size:0.92rem;">Left: drag Hand Size (5 to 12 cards) to see how fast play/discard actions explode with Juggler or vouchers. Right: switch Balatro game phases to watch the legal mask zero out illegal actions and renormalize legal probabilities to 100%.</div>
        </div>
        <span class="viz-badge">Live Combinatorics + Phase Action Masking</span>
      </div>
      <div id="pviz-actions"></div>
    </div>

    <div class="grid-3">
      <div class="prose-card">
        <h3>6.2 Long horizon &amp; partial observability</h3>
        <p>
          A full run takes hundreds of turns with hidden draw-pile order, random shops, and random Boss Blinds. The
          exact same action in the same visible state can win on one draw and lose on another, making value estimates
          noisy.
        </p>
      </div>
      <div class="prose-card">
        <h3>6.3 Changing scoring rules</h3>
        <p>
          In chess the rules never change. In Balatro the scoring function rewrites itself every time you buy or move a
          joker: 150+ jokers, order-dependent <code>+Mult</code> vs <code>xMult</code>, and copiers like Blueprint and
          Brainstorm.
        </p>
      </div>
      <div class="prose-card">
        <h3>6.4 Speed &amp; honest evaluation</h3>
        <p>
          PPO needs 100M–300M steps. The real game runs at ~1–10 decisions/s; our native Rust + AMX + Metal stack runs
          at <strong>70,000+ real steps/s</strong> across 3 parallel seeds. And because luck is huge, we score 3
          independent training copies across 1,000 fixed held-out deals (3,000 games) with Wilson 95% intervals.
        </p>
      </div>
    </div>
  </section>

  <!-- SECTION 7: GYMNASIUM -->
  <section id="s7">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 7 · The Code Contract</div>
        <h2>The Standard Environment Interface: Gymnasium</h2>
        <p class="section-sub">
          Almost every RL library expects the environment to implement four methods from the
          <a href="https://gymnasium.farama.org">Gymnasium</a> API.
        </p>
      </div>
    </div>

    <div class="split-band">
      <pre><code><span class="k">import</span> gymnasium <span class="k">as</span> gym
<span class="k">import</span> numpy <span class="k">as</span> np

<span class="k">class</span> BalatroEnv(gym.Env):
    <span class="k">def</span> __init__(self):
        <span class="c"># What observations look like (shape + value ranges)</span>
        self.observation_space = gym.spaces.Box(low=0, high=1, shape=(OBS_DIM,), dtype=np.float32)
        <span class="c"># What actions look like. Discrete(n) = integer 0..n-1</span>
        self.action_space = gym.spaces.Discrete(N_ACTIONS)

    <span class="k">def</span> reset(self, seed=None, options=None):
        <span class="c"># Start a new run. Return (observation, info_dict)</span>
        ...
        <span class="k">return</span> obs, {{}}

    <span class="k">def</span> step(self, action):
        <span class="c"># Apply the action. Return (obs, reward, terminated, truncated, info)</span>
        <span class="c"># terminated = run ended (won/lost); truncated = step cap hit</span>
        ...
        <span class="k">return</span> obs, reward, terminated, truncated, info

    <span class="k">def</span> action_masks(self):      <span class="c"># convention used by sb3-contrib MaskablePPO</span>
        <span class="k">return</span> legal_mask         <span class="c"># np.bool_ array of length N_ACTIONS</span></code></pre>

      <div class="prose-card">
        <h3>Two design choices live inside this wrapper</h3>
        <ol>
          <li><strong>Observation encoding:</strong> Turning hand, deck, jokers, cash, shop shelves, vouchers, and
            blind info into clean numbers (only public information a human player can legally see, log-scaling huge chip
            totals).</li>
          <li><strong>Action encoding &amp; masking:</strong> Mapping every legal play, discard, shop action, pack pick,
            blind skip, and joker move into our <code>2,304</code>-action space with an exact boolean mask on every
            turn.</li>
        </ol>
        <p>Everything else, from rollout collection to PPO gradient updates, plugs straight into the interface.</p>
      </div>
    </div>
  </section>

  <!-- SECTION 8: PIPELINE -->
  <section id="s8">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 8 · Workflow</div>
        <h2>A Typical Training Pipeline</h2>
        <p class="section-sub">Most major gains come from observation design, reward hygiene, and exploration schedules rather than switching RL algorithms.</p>
      </div>
    </div>

    <div class="pipeline-steps">
      <div class="pstep"><div class="pnum">Step 1</div><h4>Fast Env</h4><p>Native simulator matching exact Balatro rules at thousands of steps/s.</p></div>
      <div class="pstep"><div class="pnum">Step 2</div><h4>Baselines</h4><p>Random and simple heuristics so you know real learning happened.</p></div>
      <div class="pstep"><div class="pnum">Step 3</div><h4>Single Blind</h4><p>Verify PPO + masking clears one blind quickly on a laptop.</p></div>
      <div class="pstep"><div class="pnum">Step 4</div><h4>Full Run</h4><p>Scale up to full L3 Red Deck with shop, packs, vouchers, and moves.</p></div>
      <div class="pstep"><div class="pnum">Step 5</div><h4>Diagnose</h4><p>Watch return, entropy, <code>approx_kl</code>, value loss, and cap hits.</p></div>
      <div class="pstep"><div class="pnum">Step 6</div><h4>Evaluate</h4><p>Score 3+ seeds on fixed held-out deals with confidence intervals.</p></div>
      <div class="pstep loop"><div class="pnum">Step 7 &circlearrowleft;</div><h4>Iterate</h4><p>Inspect real losses and refine schedules, observations, or architecture.</p></div>
    </div>
  </section>

  <!-- SECTION 9: LIBRARIES -->
  <section id="s9">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 9 · Ecosystem</div>
        <h2>Libraries You Will Actually Touch</h2>
      </div>
    </div>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Library</th><th>What it is</th><th>Why it matters here</th></tr></thead>
        <tbody>
          <tr><td class="term"><a href="https://gymnasium.farama.org">Gymnasium</a></td><td>The environment API</td><td>You implement it once.</td></tr>
          <tr><td class="term"><a href="https://stable-baselines3.readthedocs.io">Stable-Baselines3</a> + <a href="https://sb3-contrib.readthedocs.io">sb3-contrib</a></td><td>Batteries-included PPO/DQN in PyTorch; sb3-contrib has <code>MaskablePPO</code></td><td>Fastest route to a working masked agent.</td></tr>
          <tr><td class="term"><a href="https://docs.cleanrl.dev">CleanRL</a></td><td>Single-file reference implementations</td><td>Best for reading what PPO actually does (~300 clear lines).</td></tr>
          <tr><td class="term"><a href="https://docs.ray.io/en/latest/rllib/">RLlib (Ray)</a></td><td>Distributed RL</td><td>Useful if scaling across clusters of machines.</td></tr>
          <tr><td class="term"><a href="https://pytorch.org">PyTorch</a></td><td>Neural networks</td><td>Models, autograd, and custom Metal/AMX kernels sit on top of it.</td></tr>
          <tr><td class="term"><a href="https://www.tensorflow.org/tensorboard">TensorBoard</a> / <a href="https://wandb.ai">Weights &amp; Biases</a></td><td>Experiment tracking</td><td>Essential for catching entropy collapse or KL spikes early.</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- SECTION 10: GLOSSARY -->
  <section id="s10">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 10 · Quick Reference</div>
        <h2>Glossary</h2>
      </div>
    </div>
    <dl class="gloss-grid">
      <div class="gloss-item"><dt>Action masking</dt><dd>Zeroing out illegal actions before sampling probabilities.</dd></div>
      <div class="gloss-item"><dt>Advantage</dt><dd>How much better an action was than the state average: <code>Q(s,a) &minus; V(s)</code>.</dd></div>
      <div class="gloss-item"><dt>Behaviour cloning</dt><dd>Supervised learning of a policy from recorded demonstrations.</dd></div>
      <div class="gloss-item"><dt>Curriculum</dt><dd>Training on easier subproblems before the full run.</dd></div>
      <div class="gloss-item"><dt>Entropy</dt><dd>Spread of the policy's action probabilities; measures how open-minded the agent is.</dd></div>
      <div class="gloss-item"><dt>Episode</dt><dd>One complete run of Balatro from Ante 1 to win or defeat.</dd></div>
      <div class="gloss-item"><dt>GAE</dt><dd>Generalised Advantage Estimation; balances bias and variance when estimating advantage in PPO.</dd></div>
      <div class="gloss-item"><dt>KL divergence (<code>approx_kl</code>)</dt><dd>Measures how abruptly the policy changed in one PPO update.</dd></div>
      <div class="gloss-item"><dt>Model-free vs Model-based</dt><dd>Learning directly from trial and error (PPO, DQN) vs planning by simulating futures (MCTS, MuZero).</dd></div>
      <div class="gloss-item"><dt>Off-policy vs On-policy</dt><dd>Learning from an old replay buffer (DQN) vs only from fresh games played by the current policy (PPO).</dd></div>
      <div class="gloss-item"><dt>Reward shaping</dt><dd>Adding intermediate feedback signals to make sparse long-horizon tasks learnable.</dd></div>
      <div class="gloss-item"><dt>Rollout &amp; Vectorised env</dt><dd>Collecting a batch of experience across N parallel Balatro games at once.</dd></div>
    </dl>
  </section>

  <!-- SECTION 11: READING LIST -->
  <section id="s11">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 11 · Go Deeper</div>
        <h2>Free Resources, in the Order to Read Them</h2>
      </div>
    </div>
    <div class="prose-card" style="margin-top:18px;">
      <ol style="margin:0;">
        <li><a href="https://spinningup.openai.com/en/latest/spinningup/rl_intro.html">OpenAI Spinning Up: Key Concepts</a> and <a href="https://spinningup.openai.com/en/latest/spinningup/rl_intro2.html">Kinds of RL Algorithms</a>. Two hours. The cleanest conceptual introduction.</li>
        <li><a href="http://incompleteideas.net/book/the-book-2nd.html">Sutton &amp; Barto, <em>Reinforcement Learning: An Introduction</em></a> (free PDF). Chapters 1, 3, 6, and 13.</li>
        <li><a href="https://www.davidsilver.uk/teaching/">David Silver's UCL RL lectures</a>. Lectures 1–4 and 7.</li>
        <li><a href="https://docs.cleanrl.dev/rl-algorithms/ppo/">CleanRL PPO</a>, alongside <a href="https://iclr-blog-track.github.io/2022/03/25/ppo-implementation-details/">The 37 Implementation Details of PPO</a>.</li>
        <li><a href="https://gymnasium.farama.org/introduction/basic_usage/">Gymnasium: Basic usage</a> and <a href="https://gymnasium.farama.org/introduction/create_custom_env/">Make your own custom environment</a>.</li>
        <li><a href="https://stable-baselines3.readthedocs.io/en/master/guide/quickstart.html">Stable-Baselines3 quickstart</a>, then <a href="https://sb3-contrib.readthedocs.io/en/master/modules/ppo_mask.html">sb3-contrib MaskablePPO</a>.</li>
        <li><a href="https://huggingface.co/learn/deep-rl-course">Hugging Face Deep RL Course</a>. Hands-on and free.</li>
      </ol>
    </div>
  </section>

  <!-- SECTION 12: BALATRO MAP & PROBLEM LEVELS -->
  <section id="s12">
    <div class="section-head">
      <div>
        <div class="eyebrow">Section 12 · Community &amp; Roadmap</div>
        <h2>Where Each Idea Shows Up in Balatro RL</h2>
        <p class="section-sub">Every concept in this primer connects to public Balatro RL projects and to our own v3 experiments.</p>
      </div>
    </div>

    <div class="table-wrap">
      <table>
        <thead><tr><th>Concept (section)</th><th>Balatro projects and papers</th></tr></thead>
        <tbody>
          <tr><td class="term">Gymnasium env, observation encoding (&sect;7)</td><td><a href="https://github.com/TylerFlar/jackdaw-balatro">jackdaw-balatro</a> (235-d global + entity arrays); <a href="https://github.com/taggarttufte/balatro-rl">taggarttufte V7</a> (434-d flat); <a href="https://github.com/jarmstrong158/Balatron">Balatron</a> (842-d)</td></tr>
          <tr><td class="term">Action masking, flat Discrete (&sect;6)</td><td><a href="https://github.com/TylerFlar/jackdaw-balatro">jackdaw</a> Discrete(500); <a href="https://github.com/stratosfearwashere-create/balatro_rl">stratosfearwashere</a> 476 actions; <a href="https://github.com/VinayakMaharaj/balatro_research">Maharaj &amp; Hosein</a> MaskablePPO</td></tr>
          <tr><td class="term">Hierarchical / factored actions (&sect;6)</td><td><a href="https://github.com/taggarttufte/balatro-rl">taggarttufte V7</a>: intent head + 8 per-card scores &rarr; softmax over 218 subsets</td></tr>
          <tr><td class="term">Autoregressive / pointer actions (&sect;6)</td><td><a href="https://github.com/PrimalMentat15/Gambit">Gambit</a>, <a href="https://github.com/StevenLi-phoenix/laya-balatro">laya-balatro</a>, <a href="https://github.com/Daz029/balatro-strategy">Daz029</a></td></tr>
          <tr><td class="term">PPO (&sect;4)</td><td><a href="https://github.com/TylerFlar/jackdaw-balatro">jackdaw train_ppo.py</a>, <a href="http://riull.ull.es/xmlui/handle/915/42694">ULL thesis</a> (SB3), <a href="https://github.com/PrimalMentat15/Gambit">Gambit</a> (CleanRL), <a href="https://github.com/Michael-OvO/balatro-rl">Michael-OvO</a> (JAX), and our own v3 stack</td></tr>
          <tr><td class="term">DQN (&sect;4)</td><td><a href="https://github.com/veer-mehta/joqer-engine">joqer-engine</a> (Double DQN), <a href="https://github.com/BenjaminHinchliff/csc470-balatrobot">csc470-balatrobot</a></td></tr>
          <tr><td class="term">MCTS / Gumbel search (&sect;4)</td><td><a href="https://github.com/Khetnen/balatro-zero">balatro-zero</a>, <a href="https://github.com/taggarttufte/balatro-1v1">balatro-1v1</a> expectimax, <a href="https://github.com/DrLatBC/JackPotts">JackPotts</a> Monte-Carlo rollouts</td></tr>
          <tr><td class="term">Partial observability (&sect;6)</td><td><a href="https://github.com/taggarttufte/balatro-1v1">balatro-1v1</a> clairvoyance test: 63% &rarr; 33% Ante 1 clears once future draws are hidden</td></tr>
          <tr><td class="term">Behaviour cloning, DAgger (&sect;4)</td><td><a href="https://github.com/ROrmand/Balatro-AI-Project">ROrmand</a>, <a href="https://github.com/stratosfearwashere-create/balatro_rl">stratosfearwashere</a>, <a href="https://github.com/StevenLi-phoenix/laya-balatro">laya</a>; dataset <a href="https://huggingface.co/datasets/makemake/5k-balatro-games">makemake/5k-balatro-games</a></td></tr>
          <tr><td class="term">Reward shaping hazards (&sect;5)</td><td><a href="https://github.com/taggarttufte/balatro-rl">taggarttufte V7</a> (joker lock-in); Maharaj's PPO hoarding cash; our Ablation A Hieroglyph loophole</td></tr>
          <tr><td class="term">Environment speed (&sect;6)</td><td>Real game 2–15 s/step; Python sim ~1,500 steps/s; our native Rust + Metal NA stack 70,000+ real steps/s</td></tr>
          <tr><td class="term">Real game bridge</td><td><a href="https://github.com/coder/balatrobot">coder/balatrobot</a> (JSON-RPC over HTTP) on <a href="https://github.com/ethangreen-dev/lovely-injector">Lovely</a> + <a href="https://github.com/Steamodded/smods">Steamodded</a></td></tr>
        </tbody>
      </table>
    </div>

    <div class="levels">
      <div class="level"><div class="n">L1</div><div><strong>Hand play only.</strong><p>Fixed jokers and deck, no shop. Choose play/discard subsets to beat one blind.</p></div></div>
      <div class="level"><div class="n">L2</div><div><strong>Antes with scripted shop.</strong><p>Adds blind selection and Boss Blinds while a heuristic handles shop visits.</p></div></div>
      <div class="level"><div class="n">L3</div><div><strong>Full run from scratch (where we are now).</strong><p>Zero scripts anywhere: our pure-RL v3 agent currently hits <strong>39.90%</strong> pooled (<strong>46.3%</strong> single-seed high) on Red Deck White Stake, aiming for 50% consistency.</p></div></div>
    </div>

    <div class="callout gold" style="margin-top:20px;">
      <strong>Ready to see these concepts in a real experiment?</strong> Open our interactive
      <a href="v3_jm_silu_ent100_explainer.html">Entry 85: Decoupled-Entropy 200M vs 300M Explainer</a> or browse the
      full <a href="results_dashboard.html">Results Dashboard</a> and <a href="lab_notebook.html">Lab Notebook</a>.
    </div>
  </section>

  <footer class="page-foot">
    <div>Balatro RL Primer · Interactive Visual Edition (Dec 2026) · Prose: Gemini 4 Neon · Interactive Animations: GPT-6.3-Astra</div>
    <div><a href="index.html">All project pages</a> &middot; <a href="v3_jm_silu_ent100_explainer.html">Entry 85 explainer</a> &middot; <a href="results_dashboard.html">Results dashboard</a> &middot; <a href="lab_notebook.html">Lab notebook</a></div>
  </footer>
</main>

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
  if (typeof window.initPrimerViz === "function") {{
    window.initPrimerViz();
  }}
}})();
</script>
</body>
</html>
"""


def main() -> None:
    OUT_HTML.write_text(build_html(abs_images=False), encoding="utf-8")
    PREVIEW_HTML.parent.mkdir(parents=True, exist_ok=True)
    PREVIEW_HTML.write_text(build_html(abs_images=True), encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")
    print(f"Wrote {PREVIEW_HTML} ({PREVIEW_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
