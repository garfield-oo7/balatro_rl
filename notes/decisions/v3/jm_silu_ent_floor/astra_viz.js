(() => {
  'use strict';
  const $ = (id) => document.getElementById(id);
  const css = `
  .ef {font: 0.93rem/1.45 var(--font-body);color:var(--fg);min-width:0;font-variant-numeric:tabular-nums}
  .ef * {box-sizing:border-box;min-width:0}
  .ef .ef-row {display:flex;align-items:center;flex-wrap:wrap;gap:8px 14px;margin:12px 0}
  .ef .ef-grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,410px),1fr));gap:14px;margin:12px 0}
  #viz-4-stalling .ef-grid {grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr))}
  @media(min-width:830px) and (max-width:1190px) {
    #viz-4-stalling .ef-panel:last-child {grid-column:1/-1}
    #viz-4-stalling .ef-panel:last-child [data-tip] {display:inline-block;width:48%;margin-right:2%}
  }
  .ef .ef-panel {border:1px solid var(--line);border-radius:13px;background:var(--panel-alt);padding:clamp(10px,1.2vw,18px)}
  .ef .ef-note {background:var(--felt-soft);border-left:4px solid var(--felt);border-radius:7px;padding:11px 14px;margin:12px 0}
  .ef h4 {font:700 1.1rem/1.3 var(--font-display);margin:0 0 9px;color:var(--fg)}
  .ef .ef-small {font-size:.84rem;color:var(--muted);margin:7px 0}
  .ef .ef-num {font:600 .88rem/1.45 var(--font-mono);white-space:nowrap}
  .ef button {font:600 .85rem/1.3 var(--font-body);padding:8px 12px;min-height:36px;color:var(--fg);border:1px solid var(--line);background:var(--panel);border-radius:20px;cursor:pointer}
  .ef button:hover,.ef button[aria-pressed=true] {border-color:var(--felt);background:var(--felt-soft);color:var(--felt)}
  .ef button[aria-pressed=true] {box-shadow:inset 0 0 0 1px var(--felt)}
  .ef button:disabled {opacity:.42;cursor:default}
  .ef :focus-visible {outline:2px solid var(--accent-blue);outline-offset:2px}
  .ef .ef-scroll {overflow-x:auto;overscroll-behavior-x:contain}
  .ef svg.ef-chart {display:block;width:100%;min-width:var(--ef-min);font:12px var(--font-mono);overflow:hidden}
  .ef svg text {pointer-events:none}
  .ef [data-tip] {cursor:crosshair}
  .ef circle[data-tip]:is(:hover,:focus) {stroke:var(--fg);stroke-width:2.5;outline:none}
  .ef rect[data-tip]:is(:hover,:focus) {fill:var(--accent-blue);fill-opacity:.09;outline:none}
  #ef-tooltip {position:fixed;z-index:10000;pointer-events:none;max-width:min(360px,calc(100vw - 16px));max-height:calc(100vh - 16px);overflow:auto;background:var(--panel);color:var(--fg);border:1px solid var(--line);border-radius:10px;box-shadow:var(--shadow);font:500 .8rem/1.5 var(--font-mono);padding:9px 13px;white-space:pre-line;overflow-wrap:anywhere}
  .ef .ef-track {height:9px;background:var(--line);border-radius:6px;overflow:hidden;display:flex;margin:5px 0}
  .ef .ef-track i {display:block;height:100%}
  .ef .ef-bars {display:grid;grid-template-columns:minmax(82px,1fr) 2fr auto;align-items:center;gap:5px 12px}
  .ef .ef-rail {display:grid;grid-template-columns:repeat(5,1fr);gap:5px;padding:9px;background:var(--felt-deep);border-radius:12px;margin:12px 0}
  .ef .ef-joker {display:flex;flex-direction:column;align-items:center;justify-content:space-between;gap:6px;min-height:132px;border:2px solid var(--line);background:var(--panel);border-radius:8px;padding:6px 3px;text-align:center;font:700 .92rem/1.16 var(--font-display);overflow-wrap:anywhere}
  .ef .ef-joker small {font:600 .67rem/1.25 var(--font-mono);text-transform:uppercase;color:var(--muted)}
  .ef .ef-emblem {display:block;width:34px;height:34px;flex:none;border-radius:50%;background:var(--felt-soft);color:var(--felt);padding:5px}
  .ef .ef-new .ef-emblem {background:var(--panel);color:var(--gold)}
  .ef .ef-joker b {font:600 .72rem var(--font-mono);background:var(--accent-blue-soft);color:var(--accent-blue);border-radius:4px;padding:2px}
  .ef .ef-new {border-color:var(--gold);background:var(--gold-soft)}
  .ef .ef-empty {border:1px dashed var(--panel);opacity:.35;background:transparent}
  .ef .ef-timeline {position:relative;height:20px;border-radius:5px;background:var(--line);margin:12px 0}
  .ef .ef-timeline i {position:absolute;top:0;height:100%;border-radius:3px}
  .ef .ef-slider {display:grid;grid-template-columns:1fr auto;gap:6px;margin:12px 0}
  .ef input[type=range] {grid-column:1/-1;width:100%;accent-color:var(--felt)}
  .ef .ef-legend {display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,255px),1fr));gap:7px;margin:10px 0}
  .ef .ef-legend button {text-align:left;border-radius:9px}
  .ef .ef-legend button[aria-pressed=true] {background:var(--panel-alt);border-color:var(--line);color:var(--fg);box-shadow:none}
  .ef .ef-legend button:hover {border-color:var(--felt)}
  .ef .ef-legend small {color:var(--muted);margin-left:31px}
  .ef .ef-legend button[aria-pressed=false] {text-decoration:line-through;color:var(--muted)}
  @media(max-width:560px) {
    .ef .ef-row {gap:6px}
    .ef .ef-rail {grid-template-columns:repeat(auto-fit,minmax(74px,1fr))}
    .ef .ef-joker {min-height:105px}
    .ef .ef-num {font-size:.78rem}
  }`;

  const green = 'felt',
    blue = 'accent-blue',
    red = 'chip',
    purple = 'accent-purple',
    gold = 'gold';
  const copies = [blue, purple, red];
  const color = (c) => 'var(--' + c + ')';
  const fmt = (n) => n.toLocaleString('en-US');
  const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
  const row = (s) => `<div class="ef-row">${s}</div>`;
  const grid = (s) => `<div class="ef-grid">${s}</div>`;
  const panel = (h, s) => `<section class="ef-panel"><h4>${h}</h4>${s}</section>`;
  const note = (s) => `<div class="ef-note">${s}</div>`;
  const small = (s) => `<div class="ef-small">${s}</div>`;
  const num = (s, c = 'fg') => `<span class="ef-num" style="color:${color(c)}">${s}</span>`;
  const key = (label, c) => `<span><b style="color:${color(c)}">●</b> ${label}</span>`;
  const segment = (v, max, c) => `<i style="width:${Math.min(100, (100 * v) / max)}%;background:${color(c)}"></i>`;
  const track = (s) => `<div class="ef-track">${s}</div>`;
  const bar = (v, max, c) => track(segment(v, max, c));
  const bars = (s) => `<div class="ef-bars">${s}</div>`;
  const button = (action, value, label, on) =>
    `<button type="button" data-action="${action}" data-val="${value}" ${on == null ? '' : 'aria-pressed="' + on + '"'}>${label}</button>`;
  const pills = (action, labels, current) =>
    row(labels.map((s, i) => button(action, i, s, i === current)).join(''));
  const tip = (s, tab = 0) => `data-tip="${esc(s)}" tabindex="${tab}" aria-label="${esc(s)}"`;
  const line = (x, y, X, Y, c = 'line', w = 1, dash = '') =>
    `<line x1="${x}" y1="${y}" x2="${X}" y2="${Y}" stroke="${color(c)}" stroke-width="${w}" stroke-dasharray="${dash || 'none'}"/>`;
  const label = (x, y, s, a = 'middle', c = 'muted') =>
    `<text x="${x}" y="${y}" text-anchor="${a}" fill="${color(c)}">${s}</text>`;
  const rect = (x, y, w, h, c) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="5" fill="${color(c)}"/>`;
  const dot = (x, y, c, s, r = 5, tab = 0) =>
    `<circle cx="${x}" cy="${y}" r="${r}" stroke="${color('panel')}" stroke-width="1.5" fill="${color(c)}" ${s ? tip(s, tab) : ''}/>`;
  const range = (n, step = 1, start = 0) => Array.from({ length: n }, (_, i) => start + i * step);
  const scale = (a, b, l, r) => (v) => l + ((r - l) * (v - a)) / (b - a);
  const svg = (title, w, h, s, min = 520) =>
    `<div class="ef-scroll"><svg class="ef-chart" style="--ef-min:${min}px" viewBox="0 0 ${w} ${h}" aria-label="${title}" role="group">${s}</svg></div>`;
  function axes(width, xs, ys, { height = 294, unit = 'M', suffix = '', right = 27, yFormat = String } = {}) {
    const l = 61,
      r = width - right,
      t = 26,
      b = height - 34;
    const x = scale(xs[0], xs[xs.length - 1], l, r),
      y = scale(ys[0], ys[ys.length - 1], b, t);
    const ticks =
      ys.map((v) => line(l, y(v), r, y(v)) + label(l - 9, y(v) + 4, yFormat(v) + suffix, 'end')).join('') +
      xs.map((v) => label(x(v), b + 21, v + unit)).join('');
    function curve(data, c, w = 2.6, dash = '', opacity = 1) {
      return `<polyline fill="none" stroke="${color(c)}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round" stroke-dasharray="${dash || 'none'}" opacity="${opacity}" points="${data.map(([u, v]) => x(u) + ',' + y(v)).join(' ')}"/>`;
    }
    // One focusable strip per time point keeps coincident traces accessible.
    function probes(steps, describe) {
      return steps
        .map((v, i) => {
          const a = i ? (x(v) + x(steps[i - 1])) / 2 : l - 5;
          const z = i + 1 < steps.length ? (x(v) + x(steps[i + 1])) / 2 : r + 5;
          return `<rect x="${a}" y="${t - 6}" width="${z - a}" height="${b - t + 12}" fill="transparent" ${tip(describe(v, i), i ? -1 : 0)}/>`;
        })
        .join('');
    }
    return { l, r, t, b, x, y, ticks, curve, probes, draw: (title, s) => svg(title, width, height, s) };
  }

  let tooltip, timer, observer;
  const redraws = new WeakMap();
  function hide() {
    tooltip.hidden = true;
  }
  function setup() {
    if (!$('astra-viz-styles')) {
      const style = document.createElement('style');
      style.id = 'astra-viz-styles';
      style.textContent = css;
      document.head.appendChild(style);
    }
    if (tooltip) return hide();
    tooltip = $('ef-tooltip') || document.body.appendChild(document.createElement('div'));
    tooltip.id = 'ef-tooltip';
    tooltip.setAttribute('role', 'tooltip');
    hide();
    function show(e) {
      const target = e.target.closest('.ef [data-tip]');
      if (!target) return hide();
      if (tooltip.textContent !== target.dataset.tip) tooltip.textContent = target.dataset.tip;
      tooltip.hidden = false;
      const box = target.getBoundingClientRect();
      const x = e.clientX ?? box.left + box.width / 2,
        y = e.clientY ?? box.top + box.height / 2;
      const w = tooltip.offsetWidth,
        h = tooltip.offsetHeight;
      tooltip.style.left =
        Math.max(8, Math.min(innerWidth - w - 8, x + w + 20 > innerWidth ? x - w - 12 : x + 12)) + 'px';
      tooltip.style.top =
        Math.max(8, Math.min(innerHeight - h - 8, y + h + 22 > innerHeight ? y - h - 12 : y + 14)) + 'px';
    }
    document.addEventListener('pointermove', show);
    document.addEventListener('pointerdown', show);
    document.addEventListener('focusin', show);
    document.addEventListener('focusout', hide);
    document.addEventListener('pointerout', hide);
    window.addEventListener('scroll', hide, true);
    window.addEventListener('resize', hide);
    if (window.ResizeObserver) {
      observer = new ResizeObserver((entries) => {
        // Chart height can change with width. Redraw after the current layout pass.
        requestAnimationFrame(() => {
          for (const { target } of entries) redraws.get(target)?.();
        });
      });
    }
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') hide();
      if (!e.target.matches('.ef rect[data-tip]')) return;
      const next =
        e.key === 'ArrowRight'
          ? e.target.nextElementSibling
          : e.key === 'ArrowLeft'
            ? e.target.previousElementSibling
            : null;
      if (next?.matches('rect[data-tip]')) {
        e.preventDefault();
        next.focus();
      }
    });
  }

  const state = {
    uncertainty: 0,
    metric: 0,
    filter: 1,
    ante: 0,
    conditional: 0,
    checkpoint: 1,
    hidden: new Set(),
    beta: 0.005,
    move: 0.25,
    entropy: 0.4,
    k: 1,
  };
  const names = {
    v3_noao200m: 'No moves 200M',
    jm_silu_100m: 'JM 100M',
    jm_silu_200m: 'JM 200M',
    ent100_200m: 'ent100 200M',
    ent100_300m: 'ent100 300M',
    ent_floor_200m: 'Floor 200M',
  };

  function hero(d, w) {
    const future = state.uncertainty === 1,
      goal = d.meta.red_deck_goal_pct;
    const compare = d.paired_comparisons.ent_floor_vs_ent100_200m;
    const x = scale(10, goal, 124, w - 78);
    const recipes = d.recipes.filter((r) => r.copies_wr.length === 3);
    let s = rect(0, 47 + 5 * 58, w, 56, 'chip-soft');
    for (const v of range(5, 10, 10)) {
      s +=
        line(x(v), 46, x(v), 393, v === goal ? green : 'line', v === goal ? 2 : 1, '4 4') +
        label(x(v), 411, v + '%');
    }
    s +=
      label(x(goal), 16, '50% Red Deck goal', 'end', green) + label(w - 4, 39, future ? 'SD (pp)' : 'Mean', 'end');
    recipes.forEach((r, i) => {
      const y = 93 + i * 58,
        m = x(r.pooled_wr),
        [lo, hi] = r.wilson95,
        cc = i === 5 ? red : 'fg';
      s +=
        label(4, y - 14, names[r.id], 'start', cc) +
        label(w - 4, y - 14, future ? '±' + r.copy_sd.toFixed(2) : r.pooled_wr.toFixed(2) + '%', 'end', cc);
      const [a, b] = future ? [Math.min(...r.copies_wr), Math.max(...r.copies_wr)] : [lo, hi];
      s += line(x(a), y, x(b), y, cc, 2) + [a, b].map((v) => line(x(v), y - 5, x(v), y + 5, cc, 2)).join('');
      s += `<path d="M${m} ${y - 7} l7 7 -7 7 -7 -7Z" fill="${color(cc)}" ${tip(names[r.id] + ' · ' + r.pooled_wr + '% pooled\nWilson 95% interval ' + lo + '–' + hi + '%\nCopy SD ' + r.copy_sd + ' percentage points')}/>`;
      r.copies_wr.forEach((v, j) => {
        const yy = y - 38 + j * 12;
        if (r.id === 'jm_silu_200m' && j === 0) {
          s += label(x(v) - 14, yy + 3, 'Best s1 · ' + v + '%', 'end', gold);
          s += `<circle cx="${x(v)}" cy="${yy}" r="9" fill="none" stroke="${color(gold)}" stroke-width="2"/>`;
        }
        s += dot(
          x(v),
          yy,
          copies[j],
          names[r.id] + ' s' + (j + 1) + ' · ' + v.toFixed(1) + '%\n' + Math.round(v * 10) + ' wins / 1,000 deals',
          future ? 6 : 5
        );
      });
    });
    const ci = compare.deal_clustered.boot_95ci_pp;
    return (
      pills(
        'uncertainty',
        [
          'These 3 Copies (Deal-level CI, p = 1.91e-29)',
          'Future Seeds (Recipe-level Welch p = ' + compare.welch_p + ')',
        ],
        state.uncertainty
      ) +
      row(
        copies.map((c, i) => key('s' + (i + 1), c)).join('') +
          '<span>◆ Pooled mean</span><span>├─┤ ' +
          (future ? 'Observed copy range' : 'Wilson 95% interval') +
          '</span>'
      ) +
      svg('Win rates by recipe and training seed', w, 422, s) +
      note(
        future
          ? `<b>Only three training seeds per recipe.</b> Floor’s copy standard deviation is ${recipes[5].copy_sd} percentage points. The Welch test cannot reliably separate the recipes. The bars span the copies we saw and do not predict the next one.`
          : `<b>Floor finished ${Math.abs(compare.deal_clustered.diff_pp).toFixed(2)} percentage points below ent100 at 200M.</b> The 95% interval for that gap groups games by deal (${ci[0].toFixed(2)} to ${ci[1].toFixed(2)} points). The paired sign test counts ${compare.pooled_sign_test.a_only} wins unique to Floor and ${compare.pooled_sign_test.b_only} unique to ent100.`
      )
    );
  }

  const metrics = [
    ['SellJoker %', 'sell_pct', 4],
    ['Sells / game (approx)', 'sells_pg', 5],
    ['BuyCard %', 'buy_pct', 6],
    ['Reroll %', 'reroll_pct', 8],
    ['OpenBooster %', 'pack_pct', 7],
    ['Policy Entropy (H)', 'entropy', 2.5],
  ];
  function selling(d, w) {
    const [title, field, max] = metrics[state.metric],
      suffix = field.endsWith('_pct') ? '%' : '';
    const chart = axes(w, range(w < 640 ? 6 : 11, w < 640 ? 40 : 20), range(6, max / 5), {
      suffix,
      yFormat: (v) => String(+v.toFixed(1)),
    });
    const { x, y, b, t, curve } = chart;
    const traces = Object.entries(d.trajectories_12).flatMap(([id, group], i) =>
      Object.entries(group).map(([seed, points], j) => ({
        name: names[id] + ' ' + seed,
        floor: id === 'ent_floor_200m',
        seed,
        c: id === 'ent_floor_200m' ? copies[j] : ['muted', gold, green][i],
        data: points.map((p) => [p.steps_m, p[field]]),
      }))
    );
    const historic = traces.filter((r) => !r.floor),
      mode = state.filter;
    const shown = traces.filter((r) => !mode || (r.floor && (mode === 1 || r.seed === 's2')));
    let s =
      rect(x(0), t, x(20) - x(0), b - t, 'gold-soft') + chart.ticks + label(x(10), 16, '0–20M', 'middle', gold);
    let band;
    if (mode === 1) {
      // Bin by logged 4M window. After 100M the short runs have finished.
      band = range(50, 4, 2).map((u) => {
        const a = historic.flatMap((r) => r.data.filter(([step]) => Math.abs(step - u) < 2).map((p) => p[1]));
        return [u, Math.min(...a), Math.max(...a), a.length];
      });
      const edge = (i) => band.map((p) => x(p[0]) + ',' + y(p[i]));
      s += `<polygon fill="${color(green)}" opacity=".18" points="${edge(1).concat(edge(2).reverse()).join(' ')}"/>`;
    }
    shown.forEach((r) => {
      s += curve(
        r.data,
        r.c,
        r.floor ? 2.8 : 1.55,
        r.floor ? '' : { s1: '', s2: '6 3', s3: '2 3' }[r.seed],
        r.floor ? 1 : 0.65
      );
    });
    const probes = range(50, 4, 2)
      .filter((v) => v < 48 || v > 76)
      .concat(range(28, 1, 48.5))
      .sort((a, b) => a - b);
    s += chart.probes(probes, (v) => {
      const lines = shown.flatMap((r) => {
        const near = r.data.reduce((a, p) => (Math.abs(p[0] - v) < Math.abs(a[0] - v) ? p : a));
        return Math.abs(near[0] - v) > 2.1
          ? []
          : [r.name + '  ' + near[1].toFixed(3) + suffix + ' · ' + near[0] + 'M'];
      });
      if (band) {
        const [u, lo, hi, n] = band[Math.floor(v / 4)];
        lines.unshift(n + ' historical · ' + lo + suffix + '–' + hi + suffix + ' · ' + u + 'M');
      }
      return title + ' · nearest samples\n' + lines.join('\n');
    });
    const legend =
      mode === 2
        ? key('Floor s2', purple)
        : (mode === 1
            ? key('Historical range · 9 copies, then 6 after 100M', green)
            : key('JM 100M', 'muted') +
              key('JM 200M', gold) +
              key('ent100 200M', green) +
              '<span>Solid s1 · dashed s2 · dotted s3</span>') +
          copies.map((c, i) => key('Floor s' + (i + 1), c)).join('');
    const z = axes(w, [45, 50, 55, 60, 65, 70, 75], range(5, 0.6), {
      height: 214,
      right: 56,
      yFormat: (v) => v.toFixed(1),
    });
    const rows = d.frozen_board_evidence.s2_recovery_table;
    const zoom =
      z.ticks +
      range(5, 3)
        .map((v) => label(z.r + 9, z.y(v / 5) + 4, v + '%', 'start', blue))
        .join('') +
      [
        ['sells_pg', purple, 1],
        ['train_wr', blue, 5],
      ]
        .map(([field, c, div]) => {
          const points = rows.map((r) => [r.step_m, r[field] / div]);
          return z.curve(points, c) + points.map(([u, v]) => dot(z.x(u), z.y(v), c)).join('');
        })
        .join('') +
      z.probes(
        rows.map((r) => r.step_m),
        (v, i) =>
          v + 'M · Floor s2\n' + rows[i].sells_pg + ' sells per game\n' + rows[i].train_wr + '% training wins'
      );
    return (
      pills(
        'metric',
        metrics.map((m) => m[0]),
        state.metric
      ) +
      pills('filter', ['All 12', 'Historical 9 band + Floor s1/s2/s3', 'Focus s2 recovery'], mode) +
      row(legend) +
      chart.draw(title + ' over training steps', s) +
      small('Training steps in millions. Hover or focus the plot and use the arrow keys for recorded values.') +
      note(
        '<b>First 20M steps.</b> Floor s3 had the highest average entropy among the three Floor copies (1.60), yet SellJoker accounted for just 0.126% of logged actions. The historical nine averaged 2.071%.'
      ) +
      panel(
        'Floor s2 recovery · 45M to 75M',
        row(key('Left · sells per game', purple) + key('Right · training win rate', blue)) +
          z.draw('Selling and training win rate on Floor s2', zoom) +
          'Selling rose from 0.08 to 2.10 per game between 50M and 64M. Wins rose later, from 3.1% at 60M to 10.9% at 71M. These windows overlap.'
      )
    );
  }

  const titleCase = (s) =>
    s
      .replace(/^(j_|bl_)/, '')
      .split('_')
      .map((x) => x.charAt(0).toUpperCase() + x.slice(1))
      .join(' ');
  const emblems = {
    j_onyx_agate: 'M3 9 8 4H16L21 9 12 21Z M3 9H21 M8 9 12 21 16 9 12 4 8 9',
    j_crafty: 'M3 20 5 14 16 3 21 8 10 19Z M5 14 10 19 M13 6 18 11',
    j_runner: 'M2 8H8 M3 12H6 M2 16H5 M12 3 7 13H12L10 21 21 9H15L18 3Z',
    j_constellation: 'M4 6 10 12 17 4 20 15 11 19 10 12 M2 6H6 M4 4V8 M15 4H19 M17 2V6 M18 15H22 M20 13V17',
    j_bootstraps: 'M4 3H13V12L20 15V20H4Z M4 16H20 M9 6H13 M9 9H13',
    j_scholar: 'M2 9 12 4 22 9 12 14Z M6 11V17Q12 21 18 17V11 M22 9V16',
    j_joker: 'M3 6 8 11 12 3 16 11 21 6 18 18H6Z M6 15H18',
    j_ice_cream: 'M6 10A6 6 0 0 1 18 10Z M7 10 12 22 17 10 M9 15 15 12',
    j_blue_joker: 'M5 3H19V21H5Z M12 6 16 12 12 18 8 12Z',
    j_banner: 'M5 22V3H20L16 8 20 13H5',
  };
  function score(b) {
    const c = b.chips >= b.target ? green : red;
    return (
      row(num(fmt(b.chips) + ' / ' + fmt(b.target), c) + num(b.outcome.toUpperCase(), c)) +
      bar(b.chips, b.target, c)
    );
  }
  function timeline(b) {
    const [first, , third, last] = b.hands;
    // The trace also records two sales during Crimson Heart, each taking one step.
    const gap = last.step - third.step,
      moves = gap > 1 ? (b.extra_steps - 2) / 3 : 0;
    const pos = scale(b.entry_step, b.end_step, 0, 100);
    const strip =
      gap > 1
        ? `<i style="left:${pos(third.step)}%;right:0;background:repeating-linear-gradient(90deg,${color(red)} 0 calc(100% / ${moves} - 1px),${color('panel')} calc(100% / ${moves} - 1px) calc(100% / ${moves}))"></i>`
        : '';
    return (
      '<h4>Crimson Heart · hand scores</h4>' +
      bars(
        b.hands.map((h) => num('Step ' + h.step) + '<span>' + h.hand_type + '</span>' + num(fmt(h.total))).join('')
      ) +
      `<div class="ef-timeline" ${tip('Steps ' + b.entry_step + ' to ' + b.end_step + ' · ' + b.extra_steps + ' extra steps')}>${strip}${b.hands
        .map((h) => `<i style="left:calc(${pos(h.step)}% - 2px);width:4px;background:${color(green)}"></i>`)
        .join('')}</div>` +
      (gap > 1
        ? `<b>${b.entry_step} → ${b.end_step} · ${moves} joker moves</b><br>Between hands at ${third.step} and ${last.step}, ${moves} moves took ${3 * moves} steps. The red marks count moves. Floor also sold Bootstraps and Onyx Agate during the boss.`
        : `<b>Steps ${first.step}–${last.step} · four consecutive hands</b><br>No extra steps. Each green mark is a hand.`)
    );
  }
  function board(d) {
    const deal = d.deal_1100768,
      i = state.ante;
    const boss = deal.ent_floor_s3.bosses[i];
    const controls = row(
      button('play', 0, timer ? 'Pause' : i === 7 ? 'Replay' : 'Play') +
        range(8)
          .map((k) => button('ante', k, 'Ante ' + (k + 1), k === i))
          .join('')
    );
    return (
      controls +
      row(num('Deal ' + deal.seed) + num(i === 7 ? 'Crimson Heart' : 'The ' + titleCase(boss.blind_key), green)) +
      grid(
        [deal.ent_floor_s3, deal.ent100_s3]
          .map((game, j) => {
            const b = game.bosses[i],
              base = game.bosses[i > 2 ? 2 : Math.max(0, i - 1)].jokers;
            let changed = 0;
            const cards = b.jokers
              .map((card) => {
                const fresh = i > 0 && !base.some((a) => a.key === card.key);
                if (fresh) changed++;
                const edition = card.edition ? '<b>' + titleCase(card.edition) + '</b>' : '';
                const mult = card.x_mult == null ? '' : '<b>×' + card.x_mult + ' Mult</b>';
                const icon = `<svg aria-hidden="true" class="ef-emblem" viewBox="0 0 24 24"><path d="${emblems[card.key]}" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="none"/></svg>`;
                return `<div class="ef-joker ${fresh ? 'ef-new' : ''}"><small>${!i ? 'Start' : fresh ? 'New' : 'Kept'}</small>${icon}<span>${titleCase(card.key)}</span><div>${edition}${mult}</div></div>`;
              })
              .join('');
            return panel(
              j ? 'ent100 s3' : 'Floor s3',
              row(num('$' + b.entry_dollars + ' at entry') + '<span>Target ' + fmt(b.target) + '</span>') +
                '<div class="ef-rail">' +
                cards +
                '<div class="ef-joker ef-empty"></div>'.repeat(5 - b.jokers.length) +
                '</div>' +
                small(
                  i > 2
                    ? changed + ' of 5 replacements since Ante 3'
                    : i
                      ? 'Gold marks additions since the previous boss.'
                      : 'Jokers at the first boss.'
                ) +
                score(b) +
                (i === 7 ? timeline(b) : '')
            );
          })
          .join('')
      ) +
      small(
        'Cards show the board at boss entry. From Ante 4 onward, gold marks jokers absent at Ante 3. Changing their order does not count as a replacement.'
      )
    );
  }

  function survival(d, w) {
    const recipe = (id) => d.recipes.find((r) => r.id === id),
      floor = recipe('ent_floor_200m').copies_detail;
    const series = [floor.s1, floor.s2, floor.s3, recipe('ent100_200m'), recipe('jm_silu_200m_s1')];
    const labels = ['Floor s1', 'Floor s2', 'Floor s3', 'ent100 200M pooled', 'JM 200M s1'];
    const colors = [...copies, green, gold],
      k = state.conditional ? 'ante_boss_cond' : 'ante_boss';
    const steps = range(8, 1, 1),
      a = axes(w, steps, range(6, 20), { unit: '', suffix: '%' });
    const start = a.x(4.5);
    let s =
      rect(start, a.t, a.r - start, a.b - a.t, 'chip-soft') +
      a.ticks +
      label((start + a.r) / 2, 16, 'Ante 5–8', 'middle', red);
    for (const i of [4, 3, 1, 0, 2]) {
      const points = series[i][k].map((v, j) => [j + 1, v]);
      s +=
        a.curve(points, colors[i], i === 2 ? 3.8 : 2.3, i === 3 ? '7 4' : i === 4 ? '2 4' : '') +
        points.map(([u, v]) => dot(a.x(u), a.y(v), colors[i], null, i === 2 ? 5 : 3.5)).join('');
    }
    s += a.probes(
      steps,
      (v, i) =>
        'Ante ' +
        v +
        ' · ' +
        (state.conditional ? 'conditional' : 'cumulative') +
        '\n' +
        series.map((r, j) => labels[j] + '  ' + r[k][i] + '%').join('\n')
    );
    const f = d.frozen_board_evidence;
    return (
      pills('conditional', ['Cumulative boss clear', 'Conditional survival'], state.conditional) +
      row(labels.map((l, i) => key(l, colors[i])).join('')) +
      a.draw('Boss survival by ante', s) +
      small(
        state.conditional
          ? 'Of those who cleared the previous boss, how many cleared this one? Ante 1 starts with every deal.'
          : 'Of all starting deals, how many cleared each boss?'
      ) +
      note(
        '<b>Floor s3 cleared Ante 8 in 128 of 294 games that cleared Ante 7 (43.5%).</b> That leaves 12.8% of all 1,000 starting deals.'
      ) +
      grid(
        panel(
          'Unchanged boards · Ante 4 to 6',
          small(
            'Both copies had at least five jokers at the Ante 4 boss and reached the Ante 6 boss on ' +
              f.matched_a4_to_a6_deals +
              ' shared deals.'
          ) +
            bars(
              [
                ['Floor s3', 'ent_floor', red],
                ['ent100 s3', 'ent100', green],
              ]
                .map(([name, id, c]) => {
                  const v = f[id + '_s3_unchanged_pct'];
                  return (
                    '<span>' +
                    name +
                    '</span>' +
                    bar(v, 100, c) +
                    num(f[id + '_s3_unchanged_count'] + ' · ' + v + '%', c)
                  );
                })
                .join('')
            )
        ) +
          panel(
            'Bought by Ante 3',
            small('Share of the final jokers bought early in games reaching Ante 6 or later.') +
              bars(
                '<span>Floor s3</span>' +
                  bar(f.a6plus_final_jokers_from_a3_s3_pct, 100, red) +
                  num(f.a6plus_final_jokers_from_a3_s3_pct + '%', red) +
                  '<span>Healthy copies</span>' +
                  bar(f.a6plus_final_jokers_from_a3_healthy_pct_range[1], 100, green) +
                  num(f.a6plus_final_jokers_from_a3_healthy_pct_range.join('–') + '%', green)
              )
          )
      )
    );
  }

  function stalling(d) {
    const {
      s3_train_windows: windows,
      s3_greedy_eval_200m: e,
      extra_steps_per_blind: rows,
    } = d.stalling_breakdown;
    const training = panel(
      'A · Sampled training, Floor s3',
      [
        ['Moves per game', 'moves_pg', purple],
        ['Share of steps spent moving', 'substep_share_pct', blue],
        ['Cap hits per game', 'cap_hits_pg', red],
      ]
        .map(([name, k, c]) => {
          const max = Math.max(...windows.map((r) => r[k]));
          return (
            small(name) +
            bars(
              windows
                .map(
                  (r) =>
                    `<span>${r.window}</span>` +
                    bar(r[k], max, c) +
                    num(r[k] + (k === 'substep_share_pct' ? '%' : ''), c)
                )
                .join('')
            )
          );
        })
        .join('') + small('The last 5M window overlaps the last 20M window. Each metric has its own scale.')
    );
    const total = e.reported_hand_decisions,
      moves = e.hand_sel_moves / 1000;
    const parts = [
      ['PlayHand', e.plays_per_game, green],
      ['Discard', e.discards_per_game, blue],
      ['MoveJoker in hand selection', moves, red],
      ['Other / rounding', total - e.plays_plus_discards - moves, gold],
    ];
    const greedy = panel(
      'B · Greedy evaluation at 200M',
      small('Reported hand decisions per game · Floor s3') +
        num(total) +
        '<div class="ef-track" style="height:32px">' +
        parts
          .map(
            ([name, v, c]) =>
              `<i ${tip(name + ' · ' + v.toFixed(3) + ' per game')} style="width:${(100 * v) / total}%;background:${color(c)}"></i>`
          )
          .join('') +
        '</div>' +
        parts.map(([n, v, c]) => row(key(n, c) + num(v.toFixed(2), c))).join('') +
        note(
          '<b>' +
            e.plays_plus_discards +
            '</b> plays and discards per game. Each move counts once here even though it takes three steps.'
        ) +
        small('Plays + discards only') +
        bars(
          [
            ['Floor s3', e.plays_plus_discards, red],
            ['Floor s1', e.s1_plays_plus_discards, blue],
            ['ent100 s3', e.ent100_s3_plays_plus_discards, green],
          ]
            .map(([n, v, c]) => '<span>' + n + '</span>' + bar(v, total, c) + num(v))
            .join('')
        )
    );
    const extra = panel(
      'C · Extra steps per blind',
      row(key('Beaten', green) + key('Lost', red)) +
        small('Greedy evaluation · common scale of 0 to 50 steps') +
        rows
          .map(
            (r) =>
              `<div ${tip(r.label + ' · beaten ' + r.beaten + ' · lost ' + r.lost)}><b>${r.label}</b>` +
              bars(
                ['beaten', 'lost']
                  .map(
                    (k, i) =>
                      '<span>' +
                      k +
                      '</span>' +
                      bar(r[k], 50, i ? red : green) +
                      num(r[k].toFixed(2), i ? red : green)
                  )
                  .join('')
              ) +
              '</div>'
          )
          .join('')
    );
    return (
      grid(training + greedy + extra) +
      note(
        `<b>${e.extra_steps_share_in_lost_blinds_pct}% of Floor s3’s extra steps came in lost blinds.</b> It hit the move cap in ${e.cap_hit_games} games. Of the ${e.ent100_won_s3_lost_total} deals ent100 s3 won and Floor s3 lost, ${e.ent100_won_s3_lost_no_cap_hit} had no cap hit for Floor.`
      )
    );
  }

  function pairs(d, w) {
    const p = d.s1_pair_comparison,
      at = state.checkpoint ? '200m' : '150m';
    const left = p.metrics['floor_s1_' + at],
      right = p.metrics['jm_s1_' + at];
    const stats = [
      ['Wins', 'wins'],
      ['Celestial packs', 'celestial_packs'],
      ['Mercury picks', 'mercury_picks'],
      ['Telescope vouchers', 'telescope'],
      ['Ante 5+ Pair share', 'pair_share_a5_pct'],
      ['Median Ante 5+ Pair score', 'median_pair_score_a5'],
    ];
    const compare = panel(
      'Shop choices and Pair scores',
      pills('checkpoint', ['150M', '200M'], state.checkpoint) +
        small('Totals over 1,000 shared deals per copy. Each pair of bars shares a scale.') +
        stats
          .map(([n, k]) => {
            const max = Math.max(1, ...Object.values(p.metrics).map((r) => r[k]));
            return (
              '<b>' +
              n +
              '</b>' +
              bars(
                [left, right]
                  .map(
                    (r, i) =>
                      '<span>' +
                      (i ? 'JM s1' : 'Floor s1') +
                      '</span>' +
                      bar(r[k], max, i ? blue : purple) +
                      num(fmt(r[k]) + (k.endsWith('pct') ? '%' : ''))
                  )
                  .join('')
              )
            );
          })
          .join('')
    );
    const deal = d.deal_1100451,
      f = deal.ent_floor_s1.bosses[7],
      jm = deal.jm_silu_200m_s1.bosses[7];
    const example = panel(
      'Amber Acorn · deal ' + deal.seed + ' at 200M',
      '<b>Floor s1 · four Pairs</b>' +
        score(f) +
        '<b>JM s1 · three Pairs</b>' +
        score(jm) +
        note('Floor finished <b>' + fmt(f.target - f.chips) + ' chips short.</b>') +
        '<h4>Same deals · 150M → 200M</h4>' +
        small('New wins minus wins lost, with entropy at 150M.') +
        p.transitions_150_to_200
          .filter((r) => r.copy.endsWith('s1'))
          .map((r) =>
            row(
              '<b>' +
                r.copy +
                '</b>' +
                num('H ' + r.h_150m) +
                num('+' + r.gained + ' − ' + r.lost + ' = +' + r.net, green)
            )
          )
          .join('')
    );
    const a = axes(
      w,
      range(6, 0.2).map((v) => +v.toFixed(1)),
      range(5, 10, 10),
      { unit: '', suffix: '%', right: 52, height: 320 }
    );
    const colors = { jm_silu_200m: blue, ent100_200m: green, ent_floor_200m: purple };
    // Label offsets separate the near-coincident ent100 s1 and s3 observations.
    const offsets = [
      [0, -13],
      [-9, -17],
      [-16, 21],
      [-15, -16],
      [8, 24],
      [25, -1],
      [0, -14],
      [0, 23],
      [0, -15],
    ];
    const scatter = p.late_entropy_scatter_9copies
      .map((r, i) => {
        const x = a.x(r.h_150m),
          y = a.y(r.wr_200m),
          [dx, dy] = offsets[i],
          c = colors[r.recipe];
        return (
          line(x, y, x + dx * 0.7, y + dy * 0.7, c) +
          label(x + dx, y + dy, r.copy, dx > 0 ? 'start' : dx < 0 ? 'end' : 'middle', c) +
          dot(
            x,
            y,
            c,
            r.copy +
              ' · H ' +
              r.h_150m +
              '\n' +
              r.wr_200m +
              '% wins at 200M\n+' +
              r.gain_150_200 +
              ' percentage points since 150M',
            5.5
          )
        );
      })
      .join('');
    return (
      grid(compare + example) +
      '<h4>Win rate at 200M vs. policy entropy at 150M</h4>' +
      a.draw('Nine trained copies, entropy versus win rate', a.ticks + scatter) +
      small('Horizontal axis · policy entropy H at 150M. Each dot represents one trained copy.') +
      note(
        `<b>Correlation r = ${p.corr_h150_vs_wr200.toFixed(2)} across nine copies.</b> At H = 0.16, ent100 s1 gained 91 wins. These runs do not establish whether raising late entropy helps.`
      )
    );
  }

  const schedulesInfo = {
    jm_silu_200m: ['JM 200M · .030 → .005', blue],
    ent100_200m: ['ent100 · .030 → .005 by 100M', green],
    ent_floor_200m: ['Floor · .020 → .005 by 200M', red],
    astra_80m: ['A · .030 → .010 by 80M', purple],
    opus_fork_50m: ['B · .0175 at 50M → .005', gold],
    alt_100m_010: ['Alternate · .030 → .010 by 100M', 'fg'],
    rejected_pw: ['Early sketch · .014 at 50M', 'muted'],
  };
  function schedules(d, w) {
    const a = axes(w, range(w < 660 ? 6 : 11, w < 660 ? 40 : 20), range(7, 0.005), {
      height: 312,
      right: 32,
      yFormat: (v) => v.toFixed(3),
    });
    const visible = d.schedules.filter((r) => !state.hidden.has(r.id));
    let s =
      rect(a.l, a.t, a.x(80) - a.l, a.b - a.t, 'felt-soft') +
      a.ticks +
      label(a.l, 16, '0–80M · identical slope', 'start', green);
    for (const r of visible) {
      const c = schedulesInfo[r.id][1],
        obs = r.status === 'observed',
        reject = r.status === 'rejected';
      s += a.curve(
        r.points,
        c,
        obs ? 3.7 : 2.5,
        obs ? '' : reject ? '1 6' : r.id === 'opus_fork_50m' ? '4 6' : '10 5',
        reject ? 0.58 : 1
      );
    }
    if (!state.hidden.has('opus_fork_50m'))
      s += dot(a.x(50), a.y(0.0175), gold) + label(a.x(50) + 4, a.y(0.0175) - 35, 'B · 50M', 'start', gold);
    if (!state.hidden.has('astra_80m'))
      s += dot(a.x(80), a.y(0.01), purple) + label(a.x(80) - 6, a.y(0.01) + 20, 'A · 80M', 'end', purple);
    if (visible.length)
      s += a.probes(
        visible[0].points.map((p) => p[0]),
        (v, i) =>
          'β at ' +
          v +
          'M\n' +
          visible.map((r) => schedulesInfo[r.id][0].split(' · ')[0] + '  ' + r.points[i][1].toFixed(5)).join('\n')
      );
    else s += label(w / 2, 148, 'Select a schedule below', 'middle', 'fg');
    const legend = d.schedules
      .map((r) => {
        const [name, c] = schedulesInfo[r.id],
          style = { proposed: 'dashed', observed: 'solid', rejected: 'dotted' }[r.status];
        return button(
          'schedule',
          r.id,
          `<span style="display:inline-block;width:27px;vertical-align:middle;border-top:3px ${style} ${color(c)}"></span> ${name}<br><small>${r.status}</small>`,
          !state.hidden.has(r.id)
        );
      })
      .join('');
    const controls = [
      ['beta', 'Entropy coefficient β', 0.04, 0.0005, 4],
      ['move', 'Move probability p_M', 1, 0.01, 2],
      ['entropy', 'Ordinary-action entropy H_real', 3, 0.01, 2],
    ];
    return (
      '<h4>Entropy coefficient β by training step</h4>' +
      a.draw('Observed and proposed entropy schedules', s) +
      '<div class="ef-legend">' +
      legend +
      '</div>' +
      small(
        'Select a legend entry to hide or restore it. Solid lines show completed runs, dashes show proposals and dots show the rejected schedule.'
      ) +
      note(
        '<b>Option A · Astra #1</b> follows the 39.90% ent100 recipe’s schedule through 80M, then holds β at 0.010. <b>Option B · Opus #1</b> starts from the ent100 copies at 50M and lowers β from 0.0175 to 0.005. Neither proposal has a measured win rate.'
      ) +
      grid(
        panel(
          'Try the entropy settings',
          controls
            .map(
              ([k, name, max, step, n]) =>
                `<label class="ef-slider">${name}<output class="ef-num" data-value="${k}">${state[k].toFixed(n)}</output><input type="range" aria-label="${name}" data-slider="${k}" min="0" max="${max}" step="${step}" value="${state[k]}"></label>`
            )
            .join('') +
            small('Moves before a loss') +
            row([0, 1, 5, 10, 55].map((v) => button('k', v, v + '', v === state.k)).join(''))
        ) + panel('What changes for the agent?', '<div data-results aria-live="polite">' + math() + '</div>')
      )
    );
  }
  function math() {
    const { beta, move, entropy, k } = state;
    const effective = (1 - move) * entropy,
      brake = -beta * move * effective,
      gain = 1 - Math.pow(0.997, 3 * k);
    return (
      small('Effective entropy · (1 − p_M) × H_real') +
      num('H_eff = ' + effective.toFixed(4), green) +
      bar(effective, 3, green) +
      small('Move-logit brake · −β × p_M × (1 − p_M) × H_real') +
      num(brake.toFixed(6), purple) +
      bar(-brake, 0.03, purple) +
      small('Discount gain on a −1 loss · 1 − 0.997^(3k)') +
      num(k + (k === 1 ? ' move' : ' moves') + ' · ' + (100 * gain).toFixed(2) + '% less loss', red) +
      bar(gain, 1, red) +
      'Each three-step move reduces the remaining loss by about 0.9%. Lower β or ordinary-action entropy weakens the push against moving. Only the move count changes the discount here.'
    );
  }

  function stop() {
    clearInterval(timer);
    timer = null;
  }
  function mount(id, view, data) {
    const el = $(id);
    if (!el) return;
    el.classList.add('ef');
    let width;
    function draw() {
      hide();
      const active = el.contains(document.activeElement) ? document.activeElement.dataset : null;
      width = el.clientWidth;
      el.innerHTML = view(data, Math.max(520, width));
      if (active?.action)
        el.querySelector(`[data-action="${active.action}"][data-val="${active.val}"]`)?.focus({
          preventScroll: true,
        });
    }
    el.onclick = (e) => {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      const { action, val } = btn.dataset;
      if (action === 'play') {
        if (timer) stop();
        else {
          if (state.ante === 7) state.ante = 0;
          timer = setInterval(() => {
            if (++state.ante === 7) stop();
            draw();
          }, 1900);
        }
      } else if (action === 'schedule') {
        if (!state.hidden.delete(val)) state.hidden.add(val);
      } else {
        if (action === 'ante') stop();
        state[action] = Number(val);
      }
      draw();
    };
    el.oninput = (e) => {
      const k = e.target.dataset.slider;
      if (!k) return;
      state[k] = e.target.valueAsNumber;
      el.querySelector('[data-value="' + k + '"]').textContent = state[k].toFixed(k === 'beta' ? 4 : 2);
      el.querySelector('[data-results]').innerHTML = math();
    };
    draw();
    redraws.set(el, () => {
      if (width !== el.clientWidth) draw();
    });
    observer?.observe(el);
  }
  window.renderEntFloorViz = function (DATA) {
    stop();
    setup();
    observer?.disconnect();
    mount('viz-0-hero-dots', hero, DATA);
    mount('viz-1-selling', selling, DATA);
    mount('viz-2-board', board, DATA);
    mount('viz-3-survival', survival, DATA);
    mount('viz-4-stalling', stalling, DATA);
    mount('viz-5-s1-pairs', pairs, DATA);
    mount('viz-6-schedules', schedules, DATA);
  };
  function init() {
    if (window.ENT_FLOOR_DATA) window.renderEntFloorViz(window.ENT_FLOOR_DATA);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, { once: true });
  else init();
})();
