(() => {
  'use strict';

  const $ = (el, selector) => el.querySelector(selector);
  const all = (el, selector) => [...el.querySelectorAll(selector)];
  const clamp = (n, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, n));
  const avg = (a) => a.reduce((s, v) => s + v, 0) / a.length;
  const pct = (n) => n.toFixed(1) + '%';
  const esc = (s) =>
    String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
  const name = (s) => esc(s).replaceAll('_', ' ');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const color = (k) => `var(--${k})`;
  const dot = (c) => `<span class="ev-dot" style="--c:${c}"></span>`;
  const label = (t) => `<div class="ev-label">${t}</div>`;
  const note = (t) => `<div class="ev-note">${t}</div>`;
  const title = (t) => `<div class="ev-name">${t}</div>`;
  const button = (t, key, cls = '') => `<button type="button" class="${cls}" data-key="${key}">${t}</button>`;
  const chip = (t, cls = '') => `<span class="ev-chip ev-${cls}">${t}</span>`;
  const svg = (w, h, desc, body) =>
    `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(desc)}">${body}</svg>`;
  const text = (x, y, t, align = 'middle', c = 'currentColor') =>
    `<text x="${x}" y="${y}" text-anchor="${align}" style="fill:${c}">${esc(t)}</text>`;
  const line = (x, y, u, v, c = 'var(--line)', extra = '') =>
    `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" ${extra}/>`;
  const path = (points, c, attrs = 'class="ev-trace"', width = 2.5) =>
    `<path d="M${points.map((p) => p.map((n) => n.toFixed(2)).join(',')).join(' L')}" pathLength="1" fill="none" stroke="${c}" stroke-width="${width}" stroke-linejoin="round" stroke-linecap="round" ${attrs}/>`;
  const circle = (x, y, c, r = 4, attrs = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" ${attrs}/>`;
  const mark = (x, y, c, info) =>
    `<g><title>${esc(info)}</title>${circle(x, y, c, 10, 'opacity=".17"')}` +
    circle(x, y, c, 5, 'stroke="var(--panel)" stroke-width="1.5"') +
    '</g>';

  function frame(
    w,
    h,
    xt,
    yt,
    { left = 44, right = 23, xf = (n) => n + 'M', yf = String, grid = 'var(--line)' } = {},
  ) {
    const top = 20,
      bottom = h - 32;
    const scale = (ticks, a, b) => (v) => a + ((v - ticks[0]) / (ticks.at(-1) - ticks[0])) * (b - a);
    const x = scale(xt, left, w - right),
      y = scale(yt, bottom, top);
    const axes =
      '<g class="ev-axis">' +
      yt.map((t) => line(left, y(t), w - right, y(t), grid) + text(left - 8, y(t) + 4, yf(t), 'end')).join('') +
      xt.map((t) => text(x(t), h - 9, xf(t))).join('') +
      '</g>';
    const band = (a, b, low, high, c) =>
      `<rect x="${x(a)}" y="${y(high)}" width="${x(b) - x(a)}" height="${y(low) - y(high)}" fill="${c}" opacity=".12"/>`;
    const read = (e) =>
      clamp((e.clientX - e.currentTarget.getBoundingClientRect().left - left) / (w - left - right));
    return { x, y, axes, top, bottom, band, read };
  }

  function animate(ms, update) {
    let id;
    const start = performance.now();
    function tick(now) {
      const t = motion.matches ? 1 : clamp((now - start) / ms);
      update(t);
      if (t < 1) id = requestAnimationFrame(tick);
    }
    tick(start);
    return () => cancelAnimationFrame(id);
  }

  const mounts = new WeakMap();
  function mount(id, render, model) {
    const el = document.getElementById('viz-' + id);
    if (!el) return;
    mounts.get(el)?.();
    el.classList.add('e100');
    el.classList.remove('ev-in');
    const clean = [],
      visible = [];
    function size(target, draw) {
      let width;
      const resize = () => {
        const w = Math.floor(target.getBoundingClientRect().width);
        if (w > 0 && width !== w) {
          width = w;
          draw(w);
        }
      };
      let pending;
      const ro = new ResizeObserver(() => {
        cancelAnimationFrame(pending);
        pending = requestAnimationFrame(resize);
      });
      ro.observe(target);
      clean.push(() => {
        ro.disconnect();
        cancelAnimationFrame(pending);
      });
      resize();
    }
    render(el, model, { size, clean, visible });
    const io = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      io.disconnect();
      el.classList.add('ev-in');
      visible.forEach((fn) => fn());
    });
    io.observe(el);
    mounts.set(el, () => {
      io.disconnect();
      clean.forEach((fn) => fn());
    });
  }

  function race(el, { recipes, goal, ref }, { size, clean, visible }) {
    const rows = [...recipes].sort((a, b) => b.pooled_wr - a.pooled_wr);
    const antes = rows[0].ante_boss.map((_, i) => i + 1),
      last = antes.length;
    const extent = goal * 1.1;
    el.innerHTML = `<div class="ev-grid ev-race">
      <div class="ev-felt">
        <div class="ev-row ev-between"><div>${label('V3_DEV · Boss survival')}${title('<span data-ante></span>')}</div>
        ${button('↻ Replay race', 'replay')}</div>
        <div class="ev-raceplot"></div>
        <input type="range" min="1" max="${last}" value="${last}" aria-label="Inspect Boss ante">
        ${note('Drag to inspect an ante. Focus a scoreboard row to follow one run.')}</div>
      <div class="ev-box" style="--goal:${(100 * goal) / extent}%">
        ${label('Finish line · Wilson 95% intervals')}${title('Win rate · Ante ' + last)}
        <div class="ev-heading ev-note"><span>Run / interval</span><span data-at></span><span>Final</span></div>
        ${rows
          .map(
            (r) => `<div class="ev-ranking" tabindex="0" style="--c:${r.c}">
          <div>${dot(r.c)}${r.name}${note(r.wilson95.map((x) => x.toFixed(2) + '%').join(' – '))}</div>
          <span class="ev-num"></span><b class="ev-num">${pct(r.pooled_wr)}</b>
          <div class="ev-whisker"><i style="left:${(100 * r.wilson95[0]) / extent}%;width:${(100 * (r.wilson95[1] - r.wilson95[0])) / extent}%"></i>
          <b style="left:${(100 * r.pooled_wr) / extent}%"></b></div></div>`,
          )
          .join('')}
        ${note(chip(pct(goal) + ' goal', 'red') + ' &nbsp; Dashed run = one training seed.')}</div></div>`;
    const plot = $(el, '.ev-raceplot'),
      range = $(el, 'input'),
      cards = all(el, '.ev-ranking');
    let position = last,
      stop,
      chart,
      lanes = [];
    function paint(p) {
      position = p;
      const a = Math.round(p);
      range.value = a;
      $(el, '[data-ante]').textContent = `Ante ${a} of ${last}`;
      $(el, '[data-at]').textContent = 'At ' + a;
      cards.forEach((card, i) => {
        $(card, 'span.ev-num').textContent = pct(rows[i].ante_boss[a - 1]);
      });
      if (!chart) return;
      $(plot, '.ev-cross').setAttribute('transform', `translate(${chart.x(p)} 0)`);
      lanes.forEach(({ token, clip }, i) => {
        const v = rows[i].ante_boss,
          j = Math.floor(p) - 1;
        const val = v[j] + ((v[j + 1] ?? v[j]) - v[j]) * (p - j - 1);
        token.setAttribute('transform', `translate(${chart.x(p)} ${chart.y(val)})`);
        clip.setAttribute('width', chart.x(p) + 1);
      });
    }
    const seek = (n) => {
      stop?.();
      paint(n);
    };
    const play = () => {
      stop?.();
      stop = animate(4600, (t) => paint(1 + (last - 1) * t));
    };
    size(plot, (w) => {
      const h = w < 470 ? 270 : 448;
      chart = frame(w, h, antes, [20, 40, 60, 80, 100], { xf: String, yf: pctInt, grid: '#ffffff35', right: 16 });
      const { x, y, axes, top, bottom, read } = chart;
      plot.innerHTML = svg(
        w,
        h,
        'Percentage of games that beat each Boss',
        axes +
          antes.map((a) => line(x(a), top, x(a), bottom, '#fff2', 'stroke-dasharray="3 5"')).join('') +
          `<g class="ev-cross">${line(0, top, 0, bottom, '#fff9', 'stroke-width="2"')}</g>` +
          rows
            .map(
              (r, i) => `<g class="ev-lane" style="color:${r.felt}">
          <clipPath id="ev-clip-${i}"><rect height="${h}"/></clipPath>
          ${path(
            r.ante_boss.map((v, j) => [x(j + 1), y(v)]),
            'currentColor',
            `clip-path="url(#ev-clip-${i})" ${r === ref ? 'stroke-dasharray=".012 .009"' : ''}`,
          )}
          <g class="ev-token">${circle(0, 0, 'currentColor', 9, 'stroke="#102d29" stroke-width="2"')}
          ${circle(0, 0, 'none', 6.6, 'stroke="#fff" stroke-width="2.5" stroke-dasharray="3 3"')}</g></g>`,
            )
            .join(''),
      );
      lanes = all(plot, '.ev-lane').map((g) => ({ token: $(g, '.ev-token'), clip: $(g, 'rect'), g }));
      plot.onpointermove = plot.onpointerdown = (e) => seek(1 + Math.round(read(e) * (last - 1)));
      paint(position);
    });
    cards.forEach((card, i) => {
      const focus = (on) =>
        lanes.forEach(({ g }, j) => {
          g.style.opacity = !on || i === j ? 1 : 0.13;
        });
      card.onmouseenter = card.onfocus = () => focus(true);
      card.onmouseleave = card.onblur = () => focus(false);
    });
    range.oninput = () => seek(+range.value);
    $(el, 'button').onclick = play;
    visible.push(play);
    clean.push(() => stop?.());
  }

  const pctInt = (v) => v + '%';
  const fields = ['entropy', 'approx_kl', 'lr_e4', 'moves', 'win_rate'];
  const training = (sets) =>
    sets[0].map((_, i) =>
      Object.fromEntries(['steps_m', ...fields].map((key) => [key, avg(sets.map((points) => points[i][key]))])),
    );
  const near = (points, step) =>
    points.reduce((p, q) => (Math.abs(p.steps_m - step) < Math.abs(q.steps_m - step) ? p : q));
  const timeline = (w, max) =>
    w < 425
      ? [0, 100, 200, max].filter((x, i, a) => i === a.indexOf(x))
      : Array.from({ length: max / 50 + 1 }, (_, i) => i * 50);

  function observatory(el, { ref, b0, b1, data }, { size, clean }) {
    const runs = [ref, b0, b1],
      active = new Set(runs);
    const max = b1.steps_m,
      cliff = b0.ent_steps_m;
    const charts = [
      ['win_rate', 'Win rate', 'V3_DEV dots · training line, 5 samples averaged', [0, 10, 20, 30, 40, 50]],
      [
        'entropy',
        'Policy entropy · nats',
        `Entropy cliff · gold band starts at ${cliff}M`,
        [0, 0.5, 1, 1.5, 2, 2.5, 3],
      ],
      [
        'approx_kl',
        'Policy churn · approx_kl',
        'Batch 1 risk · high LR × low entropy. Dashed LR × 10⁻⁴ on right',
        [0, 0.01, 0.02, 0.03, 0.04, 0.05],
      ],
      [
        'moves',
        'Joker moves per episode',
        'Individual training seeds reveal late starts',
        [0, 2, 4, 6, 8, 10, 12],
      ],
    ];
    el.innerHTML = `<div class="ev-stack"><div class="ev-box ev-stack">
      <div class="ev-row">
        ${button('▶ Play', 'play', 'ev-main')}${button('1×', 'speed')}
        <label class="ev-grow">${label('Training steps · 0 to ' + max + 'M')}<input type="range" min="0" max="${max}" aria-label="Training steps in millions"></label>
        <select aria-label="Seed mode"><option>Recipe mean</option><option>Individual seeds · s1 / s2 / s3</option></select>
      </div>
      <div class="ev-row">${runs.map((r, i) => button(dot(r.c) + r.name + (r === ref ? ' · ' + pct(r.pooled_wr) : ' · ent100'), i, 'ev-key')).join('')}
        <label class="ev-row ev-note">Readout <select aria-label="Readout series"></select></label>
      </div>
      <div class="ev-hud">${['Steps', 'Entropy', 'approx_kl', 'LR', 'Moves/ep', 'Train WR'].map((k) => `<div>${label(k)}<strong></strong></div>`).join('')}</div>
      <div class="ev-note" data-sample></div></div>
      <div class="ev-grid">${charts
        .map(
          (
            [key, t, desc],
            i,
          ) => `<div class="ev-box">${label('0' + (i + 1) + ' / training')}${title(t)}${note(desc)}
        <div class="ev-plot" data-scrub="${key}"></div></div>`,
        )
        .join('')}</div></div>`;
    const slider = $(el, 'input'),
      [mode, hud] = all(el, 'select'),
      play = $(el, '[data-key=play]');
    const speed = $(el, '[data-key=speed]'),
      cells = all(el, '.ev-hud strong'),
      keys = all(el, '.ev-key');
    let step = cliff,
      rate = 1,
      raf,
      series = [],
      focusId = b1.id;
    const panels = [];
    function update() {
      slider.value = step;
      const chosen = series.find((s) => s.id === hud.value) || series[0];
      const p = step > chosen.r.steps_m || step < chosen.points[0].steps_m ? null : near(chosen.points, step);
      const vals = p
        ? [
            p.entropy.toFixed(3),
            p.approx_kl.toFixed(4),
            p.lr_e4.toFixed(2) + 'e−4',
            p.moves.toFixed(2),
            pct(p.win_rate),
          ]
        : fields.map(() => '—');
      cells.forEach((c, i) => {
        c.textContent = i ? vals[i - 1] : Math.round(step) + 'M';
      });
      const m = chosen.milestones.find(([x]) => x === Math.round(step));
      $(el, '[data-sample]').textContent =
        (p
          ? `${chosen.name} · nearest training sample ${p.steps_m.toFixed(2)}M`
          : `${chosen.name} · outside recorded steps`) +
        (m ? ` · V3_DEV ${m[1].toFixed(2)}%` : '') +
        (mode.selectedIndex ? ' · s1 solid, s2 dashed, s3 dotted' : ' · Old 200M s1 is always one copy');
      panels.forEach((panel) => panel.move?.());
    }
    function pause() {
      cancelAnimationFrame(raf);
      raf = null;
      play.textContent = '▶ Play';
    }
    function seek(v) {
      pause();
      step = v;
      update();
    }
    function draw(panel) {
      const {
          w,
          target,
          chart: [key, t, , ticks],
        } = panel,
        h = w < 420 ? 240 : 296;
      const kl = key === 'approx_kl',
        wr = key === 'win_rate';
      const { x, y, axes, band, top, bottom, read } = frame(w, h, timeline(w, max), ticks, {
        left: kl ? 48 : 38,
        right: kl ? 36 : 22,
        yf: wr ? pctInt : String,
      });
      const lrY = (v) => bottom - (v / 3) * (bottom - top);
      let body = axes;
      if (key === 'entropy') body += band(cliff, max, 0, ticks.at(-1), 'var(--gold)');
      if (kl)
        body +=
          (active.has(b1) ? band(cliff, b0.steps_m, 0.021, 0.03, 'var(--chip)') : '') +
          [0, 1, 2, 3].map((v) => text(x(max) + 9, lrY(v) + 4, v, 'start', 'var(--muted)')).join('');
      for (const s of series) {
        const { points, r, seed } = s;
        const dash =
          seed === 's2'
            ? 'stroke-dasharray=".010 .004"'
            : seed === 's3'
              ? 'stroke-dasharray=".002 .004"'
              : 'class="ev-trace"';
        s[key + 'Plot'] = points.map((p, i) => [
          p.steps_m,
          wr ? avg(points.slice(Math.max(0, i - 4), i + 1).map((a) => a.win_rate)) : p[key],
        ]);
        body += path(
          s[key + 'Plot'].map(([a, b]) => [x(a), y(b)]),
          r.c,
          `${dash} opacity="${wr ? 0.48 : 0.88}"`,
          seed ? 1.6 : 2.3,
        );
        if (kl && (!seed || seed === 's1'))
          body += path(
            points.map((p) => [x(p.steps_m), lrY(p.lr_e4)]),
            r.c,
            'stroke-dasharray=".018 .012" opacity=".8"',
            1.7,
          );
        if (wr) {
          body += path(
            s.milestones.map(([a, b]) => [x(a), y(b)]),
            r.c,
            dash,
            2.8,
          );
          body += s.milestones
            .map(([a, b]) => mark(x(a), y(b), r.c, `${s.name} · ${a}M · ${b.toFixed(2)}%`))
            .join('');
        }
      }
      body += `<g class="ev-cursor">${line(0, top, 0, bottom, 'var(--fg)', 'stroke-dasharray="3 3"')}
        ${series.map((s) => circle(0, 0, s.r.c, 4, 'stroke="var(--panel)" stroke-width="1.5"')).join('')}</g>`;
      target.innerHTML = svg(w, h, t, body);
      const cursor = $(target, '.ev-cursor'),
        dots = all(cursor, 'circle');
      panel.move = () => {
        cursor.setAttribute('transform', `translate(${x(step)} 0)`);
        dots.forEach((d, i) => {
          const s = series[i],
            pts = s[key + 'Plot'];
          d.style.display = step < pts[0][0] || step > s.r.steps_m ? 'none' : '';
          const j = pts.findIndex((p) => p[0] >= step);
          const [a, b] = pts[j < 1 ? (j === 0 ? 0 : pts.length - 1) : j - 1];
          const v = j > 0 ? b + ((pts[j][1] - b) * (step - a)) / (pts[j][0] - a) : b;
          d.setAttribute('cy', y(v));
        });
      };
      target.onpointerdown = target.onpointermove = (e) => {
        if (e.type === 'pointerdown' || e.buttons) seek(Math.round(read(e) * max));
      };
      panel.move();
    }
    function configure() {
      keys.forEach((key, i) => {
        key.style.setProperty('--c', runs[i].c);
        key.setAttribute('aria-pressed', active.has(runs[i]));
        key.disabled = active.size === 1 && active.has(runs[i]);
      });
      series = runs
        .filter((r) => active.has(r))
        .flatMap((r) => {
          const seeds = mode.selectedIndex && r !== ref ? Object.keys(r.curves) : [null];
          return seeds.map((seed) => {
            const details = data.milestones_detail[r === b0 ? 'batch0' : 'batch1'];
            const milestones = Object.entries(r.milestones).map(([x, v]) => [
              +x,
              seed ? details[x + 'M'].copies[seed].win_rate * 100 : v,
            ]);
            return {
              r,
              seed,
              id: r.id + (seed || ''),
              name: r.name + (seed ? ' ' + seed : ''),
              points: seed ? r.curves[seed] : r.mean,
              milestones,
            };
          });
        });
      hud.innerHTML = series.map((s) => `<option value="${s.id}">${s.name}</option>`).join('');
      hud.value =
        series.find((s) => s.id === focusId)?.id ||
        series.find((s) => focusId.startsWith(s.r.id))?.id ||
        series.at(-1).id;
      panels.forEach((p) => {
        if (p.w) draw(p);
      });
      update();
    }
    keys.forEach((key, i) => {
      key.onclick = () => {
        const r = runs[i];
        if (active.has(r)) active.delete(r);
        else {
          active.add(r);
          focusId = r.id;
        }
        configure();
      };
    });
    hud.onchange = () => {
      focusId = hud.value;
      update();
    };
    mode.onchange = configure;
    slider.oninput = () => seek(+slider.value);
    speed.onclick = () => {
      rate = rate === 1 ? 2 : 1;
      speed.textContent = rate + '×';
    };
    play.onclick = () => {
      if (raf) return pause();
      if (step >= max) step = 0;
      let prev = performance.now();
      play.textContent = 'Ⅱ Pause';
      function tick(now) {
        step = Math.min(max, step + (Math.min(100, now - prev) * rate) / 65);
        prev = now;
        update();
        if (step < max) raf = requestAnimationFrame(tick);
        else pause();
      }
      raf = requestAnimationFrame(tick);
    };
    configure();
    all(el, '[data-scrub]').forEach((target, i) => {
      const panel = { target, chart: charts[i] };
      panels.push(panel);
      size(target, (w) => {
        panel.w = w;
        draw(panel);
      });
    });
    clean.push(pause);
  }

  const wakePoint = (points) => points.find((p, i) => i > 0 && p.moves >= 1 && points[i - 1].moves >= 1);
  function wakeup(el, { old, b0, b1 }, { size, clean }) {
    const groups = [old, b0, b1],
      sparks = [];
    el.innerHTML = `<div class="ev-stack">
      <div class="ev-grid ev-three">${groups
        .map(
          (r) => `<div class="ev-box">
        ${label('Moves / episode · 0 to ' + r.steps_m + 'M')}${title(dot(r.c) + r.name)}
        ${Object.entries(r.curves)
          .map(([seed, points]) => {
            const wake = wakePoint(points);
            sparks.push({ wake, points, r, seed });
            return `<div class="ev-rule"><div class="ev-row ev-between"><b class="ev-num">${seed}</b>
            ${
              wake
                ? chip(
                    'Woke @ ' + Math.round(wake.steps_m) + 'M',
                    wake.steps_m > r.ent_steps_m ? 'amber' : 'green',
                  )
                : chip('STARVED @ ~25M', 'red')
            }</div><div class="ev-spark"></div></div>`;
          })
          .join('')}</div>`,
        )
        .join('')}</div>
      ${note('Wake-up marks the second consecutive sample with ≥ 1 move per episode. Starved copies never reach that threshold. All rows share a vertical scale.')}
      <div class="ev-grid ev-rail ev-felt">
        <div><div class="ev-row ev-between">${label('Illustrative hand · purchase order')}${button('Active moves ⇄', 'active')}</div>
          <div class="ev-gap" data-rail></div></div>
        <div>${label('Boss target · 300 points')}${title('Chips × Mult = Score')}
          <div class="ev-big" data-score aria-live="polite"></div>
          <div class="ev-gap ev-row">${button('Animate reorder', 'order')}<span data-result></span></div>
          <div class="ev-gap">${note('Example only · 10 chips total, starting Mult 1. Each +Mult adds 2. Blueprint copies the ×3 immediately to its right.')}</div>
        </div>
      </div></div>`;
    const max = Math.ceil(Math.max(...sparks.flatMap((s) => s.points.map((p) => p.moves))));
    all(el, '.ev-spark').forEach((node, i) =>
      size(node, (w) => {
        const { points, wake, r, seed } = sparks[i];
        const { x, y, axes } = frame(w, 113, [0, r.steps_m / 2, r.steps_m], [0, max], { left: 25, right: 20 });
        const pts = points.map((p) => [x(p.steps_m), y(p.moves)]);
        const c = wake ? 'var(--felt)' : 'var(--chip)';
        const spot = wake || near(points, 25);
        const info = `${r.name} ${seed} · ${spot.steps_m.toFixed(2)}M · ${spot.moves.toFixed(3)} moves per episode`;
        node.innerHTML = svg(
          w,
          113,
          info,
          axes +
            `<polygon points="${x(0)},${y(0)} ${pts.map((p) => p.join(',')).join(' ')} ${x(r.steps_m)},${y(0)}" fill="${c}" opacity=".1"/>` +
            path(pts, c, 'class="ev-trace"', 1.8) +
            `<g><title>${info}</title>${circle(x(spot.steps_m), y(spot.moves), c, 4)}
        ${wake ? circle(x(spot.steps_m), y(spot.moves), 'none', 5, 'class="ev-pulse" stroke="var(--felt)" stroke-width="2"') : ''}</g>`,
        );
      }),
    );
    const rail = $(el, '[data-rail]'),
      activeBtn = $(el, '[data-key=active]'),
      result = $(el, '[data-result]');
    const cards = [
      ['+Mult', '♥', '#aa3946'],
      ['Chips', '♦', '#17666d'],
      ['Blueprint', '✧', '#275bb4'],
      ['×3 Mult', '♠', '#4a346c'],
      ['+Mult', '♣', '#a04638'],
    ];
    rail.innerHTML = svg(
      510,
      160,
      'Illustrative Joker reorder',
      cards
        .map(
          ([t, s, c], i) => `<g data-card="${i}">
      <rect x="5" y="11" width="93" height="135" rx="9" fill="#082b22" opacity=".8"/>
      <rect x="3" y="6" width="93" height="135" rx="9" fill="#fff2d2"/>
      <rect x="8" y="11" width="83" height="125" rx="6" fill="${c}"/>
      <rect x="12" y="15" width="75" height="117" rx="4" fill="none" stroke="#fff2d280" stroke-dasharray="2 3"/>
      <path d="M49 21 L81 61 49 101 17 61Z" fill="#ffffff14" stroke="#fff2d2"/>
      <text x="50" y="75" text-anchor="middle" style="font:42px Georgia,serif">${s}</text>
      <text x="50" y="121" text-anchor="middle" style="font:bold 15px var(--title)">${t}</text></g>`,
        )
        .join(''),
    );
    const nodes = all(rail, 'g'),
      delta = [0, 0, 1, 1, -2];
    let active = true,
      stop;
    function show(t) {
      const ease = t * t * (3 - 2 * t),
        lift = Math.sin(t * Math.PI);
      nodes.forEach((node, i) => {
        const x = 102 * (i + (active ? delta[i] * ease : 0));
        const y = active ? (i === 4 ? -12 : delta[i] ? 7 : 0) * lift : 0;
        node.setAttribute('transform', `translate(${x} ${y})`);
      });
      const base = (1 + 2) * 3 * 3 + 2,
        best = (1 + 2 + 2) * 3 * 3;
      const mult = Math.round(base + (active ? best - base : 0) * ease);
      $(el, '[data-score]').textContent = `10 × ${mult} = ${10 * mult}`;
      result.innerHTML = chip(
        10 * mult >= 300 ? 'Boss beaten' : active ? 'Below target' : 'Starved · no moves',
        10 * mult >= 300 ? 'green' : 'red',
      );
      $(el, '.ev-rail .ev-label').textContent =
        'Illustrative hand · ' + (active && t === 1 ? 'reordered' : 'purchase order');
    }
    activeBtn.onclick = () => {
      stop?.();
      active = !active;
      activeBtn.textContent = active ? 'Active moves ⇄' : 'Starved ⇄';
      activeBtn.setAttribute('aria-pressed', active);
      show(0);
    };
    activeBtn.setAttribute('aria-label', 'Toggle active moves versus starved');
    activeBtn.setAttribute('aria-pressed', 'true');
    $(el, '[data-key=order]').onclick = () => {
      stop?.();
      stop = animate(1000, show);
    };
    show(0);
    clean.push(() => stop?.());
  }

  // Proposal settings and hypothesis bands come from the experiment readout and draft floor preregistration.
  const proposalA = [0.02, 0.012, 200, 200],
    proposalB = [0.015, 0.008, 200, 200];
  const schedule = ([start, end, duration], step) => start + (end - start) * clamp(step / duration);
  const scheduleText = (p) => `${p[0].toFixed(3)} → ${p[1].toFixed(3)} / ${p[2]}M`;
  function balance(el, { old, b0, b1 }, { size }) {
    const runs = [old, b0, b1];
    const presets = [...runs.map((r) => [0.03, 0.005, r.ent_steps_m, r.steps_m]), proposalA];
    const sliders = [
      ['ent_start', 0.012, 0.035, 0.001],
      ['ent_final', 0.002, 0.018, 0.001],
      ['ent_schedule_steps', 50, 300, 5],
      ['run_steps', 200, 300, 100],
    ];
    const pan = (
      x,
    ) => `<g class="ev-pan" style="transform-origin:${x}px 88px"><path d="M${x} 88 l-34 51 h68Z" fill="none" stroke="var(--brass)" stroke-width="2"/>
      <path d="M${x - 36} 139 q36 35 72 0Z" fill="var(--gold)" stroke="var(--brass)" stroke-width="2"/></g>`;
    el.innerHTML = `<div class="ev-grid ev-split">
      <div class="ev-box ev-stack">
        <div>${label('Schedule sandbox · conceptual')}${title('Entropy tug-of-war')}</div>
        <div class="ev-row">${['Old 200M', 'Batch 0 · 200M', 'Batch 1 · 300M', 'Option A'].map((t, i) => button(t, i)).join('')}</div>
        <div class="ev-sliders">${sliders
          .map(
            ([k, a, b, s]) => `<label>
          <span class="ev-row ev-between"><span class="ev-note">${k}</span><output class="ev-num"></output></span>
          <input type="range" min="${a}" max="${b}" step="${s}" aria-label="${k}"></label>`,
          )
          .join('')}</div>
        <div class="ev-gauge">
          <div class="ev-row ev-between">${chip('Move starvation', 'amber')}${chip('Shop lock-in', 'red')}</div>
          ${svg(
            420,
            210,
            'Relative early and late risks',
            `<path d="M210 71 L181 190 H239Z" fill="var(--gold-soft)" stroke="var(--brass)" stroke-width="3"/>
            <rect x="140" y="187" width="140" height="8" rx="4" fill="var(--brass)"/>
            <g class="ev-beam">${pan(58)}${pan(362)}
              <rect x="46" y="82" width="328" height="12" rx="6" fill="var(--gold)" stroke="var(--brass)"/>
              ${circle(210, 88, 'var(--panel)', 11, 'stroke="var(--brass)" stroke-width="4"')}</g>`,
          )}
          <div class="ev-name" data-risk></div>${note('H_eff = (1 − p_M) × H_real · qualitative tilt only')}
        </div>
        <div>
          <label><span class="ev-row ev-between"><b>Try a move probability</b><output class="ev-num" data-pm></output></span>
            <input type="range" aria-label="Hypothetical move probability in percent" min="0" max="100" value="10" data-prob></label>
          <div class="ev-row ev-between"><span class="ev-note">Effective share of H_real</span><b class="ev-num" data-share></b></div>
          <div class="ev-track"><i style="--c:var(--felt)" data-meter></i></div>
          <div class="ev-gap ev-note" data-bonus></div>
        </div>
      </div>
      <div class="ev-box">
        ${label('Calculated · entropy bonus coefficient')}${title('<span data-schedule></span>')}
        ${note('Solid line = selected schedule. Stars mark the two tested decay endpoints.')}
        <div class="ev-plot" data-coef></div>
        <div class="ev-rule">${label('Observed · training seed means')}${title('Policy entropy & move survival')}</div>
        <div class="ev-row ev-note">${runs.map((r) => `<span>${dot(r.c)}${r.name}</span>`).join('')}</div>
        <div class="ev-plot" data-real></div>
        <div class="ev-row ev-between ev-note"><span>Solid · entropy (nats)</span><span>Dashed · moves / episode</span></div>
        <div class="ev-gap" data-observed></div>
      </div></div>`;
    const inputs = all(el, '.ev-sliders input'),
      outputs = all(el, '.ev-sliders output'),
      buttons = all(el, 'button');
    const prob = $(el, '[data-prob]');
    function effective() {
      const share = 1 - prob.value / 100;
      $(el, '[data-pm]').textContent = 'p_M = ' + prob.value + '%';
      $(el, '[data-share]').textContent = pct(share * 100);
      $(el, '[data-meter]').style.setProperty('--w', pct(share * 100));
      $(el, '[data-bonus]').textContent =
        `At 40M steps · coefficient × effective share = ${(schedule(current, 40) * share).toFixed(4)} per nat of H_real.`;
    }
    prob.oninput = effective;
    const coef = $(el, '[data-coef]'),
      real = $(el, '[data-real]');
    let width, current;
    function draw() {
      if (!width) return;
      const [, , duration, end] = current;
      const h = 220,
        w = width,
        { x, y, axes } = frame(w, h, timeline(w, 300), [0, 0.01, 0.02, 0.03, 0.04], { left: 46 });
      const points = (p) => [0, Math.min(p[2], p[3]), p[3]].map((t) => [x(t), y(schedule(p, t))]);
      coef.innerHTML = svg(
        w,
        h,
        'Entropy coefficient by step',
        axes +
          presets
            .slice(0, 2)
            .map((p, i) => path(points(p), runs[i].c, 'stroke-dasharray=".012 .009" opacity=".7"', 2))
            .join('') +
          path(points(current), 'var(--fg)', 'class="ev-trace"', 3) +
          presets
            .slice(0, 2)
            .map(
              (p, i) => `<g><title>${runs[i].name} · ${scheduleText(p)}</title>
          <text x="${x(p[2])}" y="${y(p[1]) + 6}" text-anchor="middle" style="font:22px Georgia;fill:${runs[i].c};paint-order:stroke;stroke:var(--panel);stroke-width:2">★</text></g>`,
            )
            .join('') +
          line(x(end), y(0), x(end), y(schedule(current, end)), 'var(--fg)', 'stroke-dasharray="2 3"') +
          (duration > end ? text(x(end), y(0.036), 'Run ends', 'end') : ''),
      );
    }
    function change() {
      current = inputs.map((input, i) => {
        const n = Number(input.value);
        outputs[i].textContent = i < 2 ? n.toFixed(3) : n + 'M';
        return n;
      });
      effective();
      const match = presets.findIndex((p) => p.every((v, i) => Math.abs(v - current[i]) < 1e-7));
      buttons.forEach((b, i) => b.setAttribute('aria-pressed', i === match));
      const early = schedule(current, 40),
        late = schedule(current, current[3]);
      // Beam rotation is illustrative. Compare early and final coefficients with tested schedules.
      const left = clamp(
        (early - schedule(presets[1], 40)) / (schedule(presets[0], 40) - schedule(presets[1], 40)),
      );
      const right = clamp((proposalA[1] - late) / (proposalA[1] - presets[0][1]));
      const sweet =
        Math.abs(current[0] - proposalA[0]) <= 0.002 &&
        Math.abs(late - proposalA[1]) <= 0.0011 &&
        Math.abs(current[2] - proposalA[2]) <= 25;
      const tilt = sweet ? 0 : clamp((right * 0.72 - left) * 21, -16, 16);
      $(el, '.ev-beam').style.transform = `rotate(${tilt}deg)`;
      all(el, '.ev-pan').forEach((g) => (g.style.transform = `rotate(${-tilt}deg)`));
      $(el, '.ev-gauge').classList.toggle('ev-sweet', sweet);
      $(el, '[data-risk]').textContent = sweet
        ? 'Sweet spot? · untested'
        : tilt < -1
          ? 'Early move starvation risk'
          : tilt > 1
            ? 'Late shop lock-in risk'
            : 'Balance uncertain';
      $(el, '[data-schedule]').textContent = scheduleText(current);
      $(el, '[data-observed]').innerHTML =
        runs
          .map((r, i) => {
            const n = Object.values(r.curves).filter(wakePoint).length;
            return `<div class="ev-row ev-between ev-rule">${chip(r.name, match === i ? 'green' : '')}
          <span class="ev-num">${r.mean.at(-1).entropy.toFixed(3)} nats · ${n}/${r.copies_wr.length} awake</span></div>`;
          })
          .join('') +
        note(match >= 0 && match < 3 ? 'Selected run highlighted.' : 'Untested schedule · no outcome estimate.');
      draw();
    }
    function preset(i) {
      inputs.forEach((s, j) => (s.value = presets[i][j]));
      change();
    }
    buttons.forEach((b, i) => {
      b.onclick = () => preset(i);
    });
    inputs.forEach((s) => (s.oninput = change));
    preset(1);
    size(coef, (w) => {
      width = w;
      draw();
    });
    size(real, (w) => {
      const h = 225,
        { x, y, axes } = frame(w, h, timeline(w, 300), [0, 1, 2, 3], { left: 46, right: 32 });
      real.innerHTML = svg(
        w,
        h,
        'Measured mean entropy and moves',
        axes +
          [0, 4, 8, 12].map((n) => text(x(300) + 10, y(n / 4) + 4, n, 'start', 'var(--muted)')).join('') +
          runs
            .map(
              (r) =>
                path(
                  r.mean.map((p) => [x(p.steps_m), y(p.entropy)]),
                  r.c,
                ) +
                path(
                  r.mean.map((p) => [x(p.steps_m), y(p.moves / 4)]),
                  r.c,
                  'stroke-dasharray=".005 .005" opacity=".75"',
                  1.6,
                ),
            )
            .join(''),
      );
    });
  }

  function macro(el, { data, ref, b0, b1 }, { size, clean }) {
    const runs = [ref, b0, b1],
      cases = data.case_studies;
    const metrics = [
      ['best_order_pct', 'Best Joker order', 1],
      ['order_lost_per_1k', 'Order losses / 1,000', -1],
      ['packs', 'Boosters / game', 1],
      ['celestial', 'Celestial / game', 1],
      ['vouchers', 'Vouchers / game', 1],
      ['skips', 'Skips / game', -1],
    ];
    const drift = Object.entries(data.milestones_detail.batch1).map(([t, v]) => [
      parseInt(t, 10),
      v.pooled_mechanics_per_game,
    ]);
    const turns = cases[0].left.antes.map((a) => a.ante);
    el.innerHTML = `<div class="ev-stack">
      <div class="ev-grid">
        <div class="ev-box">
          ${label('V3_DEV · final checkpoints')}${title('Joker order vs. shop choices')}
          <div class="ev-row ev-note">${runs.map((r) => `<span>${dot(r.c)}${r.name} · ${pct(r.pooled_wr)}</span>`).join('')}</div>
          <div class="ev-bars ev-gap">${metrics
            .map(([key, t, sign]) => {
              const max = Math.max(...runs.map((r) => r[key]));
              return `<div><b>${t} ${sign === 1 ? '↑' : '↓'}</b>
              ${runs
                .map((r) => {
                  const diff = sign * (r[key] - ref[key]);
                  const value =
                    key === 'best_order_pct' ? pct(r[key]) : r[key].toFixed(key === 'order_lost_per_1k' ? 1 : 2);
                  return `<div class="ev-bar" aria-label="${r.name} ${value}" title="${r.name} · ${value}">
                  <div class="ev-track"><i style="--c:${r.c};--w:${(100 * r[key]) / max}%"></i></div>
                  <span>${value}</span><b style="color:var(--${diff > 0 ? 'felt' : diff < 0 ? 'chip' : 'muted'})">${diff > 0 ? '✓' : diff < 0 ? '×' : '·'}</b></div>`;
                })
                .join('')}</div>`;
            })
            .join('')}</div>
          <div class="ev-gap">${note('✓ follows the arrow vs. old s1. × goes the other way. Each metric has its own scale.')}</div>
        </div>
        <div class="ev-box">
          ${label('Batch 1 · evaluation milestones')}${title('Shop choices over training')}
          <div class="ev-row ev-note"><span>${dot('var(--felt)')}Boosters opened / game</span><span>${dot('var(--chip)')}Blinds skipped / game</span></div>
          <div class="ev-plot"></div>
          <div class="ev-hud" style="grid-template-columns:repeat(4,1fr)">${drift
            .map(
              ([t, d]) => `<div>${label(t + 'M')}
            <strong style="color:var(--felt)">${d.OpenBooster.toFixed(2)}</strong><strong style="color:var(--chip)">${d.SkipBlind.toFixed(2)}</strong></div>`,
            )
            .join('')}</div>
        </div>
      </div>
      <div class="ev-box ev-stack">
        <div class="ev-row ev-between"><div>${label('Deal replay · V3_DEV')}${title('One deal, two policies')}</div>
          <div class="ev-row" data-deals>${cases.map((c, i) => button('#' + c.deal, i)).join('')}</div></div>
        <div class="ev-row">${button('▶ Play replay', 'play', 'ev-main')}${button('‹ Prev ante', 'prev')}${button('Next ante ›', 'next')}
          <div class="ev-pills ev-grow" aria-label="Choose ante">${turns.map((n) => button(n, n)).join('')}</div>
          <b class="ev-num" data-ante></b>
        </div>
        <div class="ev-grid" data-boards></div>
        ${note('Items are shown for the selected ante. Cash is the last logged shop balance, then the final balance at game end. Order accuracy counts hands with a recorded order search.')}
      </div></div>`;
    size($(el, '.ev-plot'), (w) => {
      const h = w < 450 ? 240 : 296,
        xt = drift.map(([t]) => t);
      const { x, y, axes } = frame(w, h, xt, [4.5, 5, 5.5, 6, 6.5], { left: 35, right: 22 });
      $(el, '.ev-plot').innerHTML = svg(
        w,
        h,
        'Booster packs and skips per game',
        axes +
          [
            ['OpenBooster', 'var(--felt)'],
            ['SkipBlind', 'var(--chip)'],
          ]
            .map(
              ([key, c]) =>
                path(
                  drift.map(([t, d]) => [x(t), y(d[key])]),
                  c,
                ) +
                drift.map(([t, d]) => mark(x(t), y(d[key]), c, `${t}M · ${key} ${d[key].toFixed(2)}`)).join(''),
            )
            .join(''),
      );
    });

    function finalBoard(side) {
      const accuracy = side.order_searched ? (100 * side.order_on_best) / side.order_searched : null;
      return `<div class="ev-gap ev-enter">
        <div class="ev-row ev-between">${label('Final Joker lineup')}
          <span class="ev-stamp">${side.won ? 'WIN' : 'DEFEATED AT ANTE ' + side.ante_reached}</span>
        </div>
        <div class="ev-jokers">${side.jokers_at_end
          .map(
            (key, i) =>
              `<div class="ev-joker ev-${['green', 'blue', 'amber', 'purple', 'red'][i % 5]}" style="--turn:${i % 2 ? 2 : -2}deg">
            <span aria-hidden="true">${['♣', '♦', '♠', '♥'][i % 4]}</span>${name(key)}</div>`,
          )
          .join('')}</div>
        <div class="ev-row ev-between">Order on best
          <b class="ev-num">${accuracy == null ? 'No searches' : `${side.order_on_best} / ${side.order_searched} · ${pct(accuracy)}`}</b>
        </div><div class="ev-track"><i style="--w:${accuracy || 0}%;--c:var(--felt)"></i></div>
        <div class="ev-gap">${note(`Game totals · ${side.blinds_beaten} beaten · ${side.skips_total} skipped · ${side.packs_total} packs · ${side.vouchers_total} vouchers`)}</div>
      </div>`;
    }

    function board(side, caption, ante) {
      const at = Math.min(side.ante_reached, ante),
        a = side.antes.find((r) => r.ante === at);
      const over = at === side.ante_reached,
        frozen = ante > at;
      const cash = over ? side.final_cash : a.cash_end;
      const rows = [
        ['Skip tags', 'blinds_skipped', 'amber'],
        ['Packs', 'packs_opened', 'green'],
        ['Vouchers', 'vouchers', 'amber'],
        ['Consumables', 'planets_tarots', 'purple'],
        ['Jokers in', 'jokers_bought', 'green'],
        ['Jokers sold', 'jokers_sold', 'red'],
      ];
      const kinds = { celestial: 'blue', buffoon: 'amber', arcana: 'purple' };
      // Earlier exports include the final failed attempt in the per-ante count.
      const failedExcluded =
        !side.won && side.antes.reduce((sum, t) => sum + t.blinds_beaten, 0) === side.blinds_beaten;
      const played = a.blinds_played ?? a.blinds_beaten + (over && failedExcluded ? 1 : 0);
      const stats = [
        ['Cash', cash == null ? '—' : '$' + cash],
        ['Played', played],
        ['Skipped', a.blinds_skipped.length],
      ];
      return `<div class="ev-box ev-board" style="--c:var(--${side.won ? 'felt' : 'chip'})">
        ${label(side.won ? 'Winner' : 'Loser')}${title(esc(caption))}
        <div class="ev-enter"><div class="ev-row ev-between">
          ${chip(`Ante ${at} · ${a.boss_beaten ? 'Boss beaten' : 'Boss uncleared'}`, a.boss_beaten ? 'green' : 'red')}
          ${frozen ? chip('Game over', 'red') : note(a.rerolls + ' shop rerolls')}
        </div>
        <div class="ev-stats">${stats.map(([t, v]) => `<div>${label(t)}<b class="ev-big">${v}</b></div>`).join('')}</div>
        ${rows
          .map(
            ([t, k, cls]) => `<div class="ev-item"><b>${t}</b>
          <div class="ev-pills">${a[k].map((v) => chip(name(v), k === 'packs_opened' ? kinds[v] || cls : cls)).join('') || note('—')}</div></div>`,
          )
          .join('')}
        ${over ? finalBoard(side) : ''}</div></div>`;
    }
    const tabs = all(el, '[data-deals] button'),
      pills = all(el, '.ev-pills button');
    const [play, prev, next] = ['play', 'prev', 'next'].map((k) => $(el, `[data-key="${k}"]`));
    let current = 0,
      ante = 1,
      timer;
    function pause() {
      clearInterval(timer);
      timer = null;
      play.textContent = '▶ Play replay';
    }
    function show(n) {
      ante = clamp(n, 1, turns.length);
      const c = cases[current];
      tabs.forEach((b, i) => b.setAttribute('aria-pressed', i === current));
      pills.forEach((b, i) => {
        b.setAttribute('aria-label', 'Ante ' + (i + 1));
        b.setAttribute('aria-pressed', i + 1 === ante);
      });
      prev.disabled = ante === 1;
      next.disabled = ante === turns.length;
      $(el, '[data-ante]').textContent = 'Ante ' + ante;
      $(el, '[data-boards]').innerHTML = board(c.left, c.winner_label, ante) + board(c.right, c.loser_label, ante);
      if (next.disabled) pause();
    }
    function seek(n) {
      pause();
      show(n);
    }
    tabs.forEach(
      (b, i) =>
        (b.onclick = () => {
          current = i;
          seek(1);
        }),
    );
    pills.forEach((b, i) => (b.onclick = () => seek(i + 1)));
    prev.onclick = () => seek(ante - 1);
    next.onclick = () => seek(ante + 1);
    play.onclick = () => {
      if (timer) return pause();
      if (next.disabled) show(1);
      play.textContent = 'Ⅱ Pause replay';
      timer = setInterval(() => show(ante + 1), 2700);
    };
    clean.push(pause);
    show(1);
  }

  function road(el, { data, old, b0, b1, ref, goal, byId }, { size }) {
    // Historical v3.0 used AO1. The README results row records 249 wins in 3,000 games.
    const origin = { name: 'v3.0 · AO1', pooled_wr: data.meta.v3_0_wr_pct ?? 8.3, c: 'var(--muted)' };
    const stages = [origin, byId.v3_noao200m, byId.jm_silu_100m, old, b1, b0];
    const plans = [proposalA, proposalB];
    el.innerHTML = `<div class="ev-stack">
      <div class="ev-box">
        <div class="ev-row ev-between">
          <div>${label('V3_DEV · recipe win rates')}${title('Road to ' + pct(goal))}</div>
          <div class="ev-row">${chip('Single copy · ' + pct(ref.pooled_wr), 'amber')}${chip('Red Deck goal · ' + pct(goal), 'red')}</div>
        </div>
        <div class="ev-plot"></div>
        <div class="ev-steps">${stages
          .map(
            (r, i) => `<div style="--c:${r.c}"><strong>${pct(r.pooled_wr)}</strong>
          ${note(i + 1 + ' · ' + r.name)}</div>`,
          )
          .join('')}</div>
        <div class="ev-gap">${note('Ranked by win rate. v3.0 used scripted Joker order. Blue Deck requires two consecutive qualifying evaluations on the separate 300-deal panel.')}</div>
      </div>
      <div class="ev-grid">${['Option A · softer start', 'Option B · warm start']
        .map((t, i) =>
          button(
            label(i ? 'Alternative' : 'Recommended') +
              '<span class="ev-name">' +
              t +
              '</span>' +
              '<span class="ev-num">' +
              scheduleText(plans[i]) +
              '</span>' +
              note(
                i
                  ? 'Resume JM-SiLU 100M with a fresh learning rate decay.'
                  : 'Train from scratch with a higher entropy floor.',
              ),
            i,
            'ev-option',
          ),
        )
        .join('')}</div>
      <div class="ev-box ev-grid ev-rail">
        <div><div data-plan></div>
          <div class="ev-gap">${note('Proposed coefficient schedule · no measured entropy or win-rate forecast.')}</div>
          <div class="ev-gap">${label('Record to goal · percentage points')}${title('+' + (goal - b0.pooled_wr).toFixed(1))}
            <div class="ev-track"><i style="--w:${(100 * b0.pooled_wr) / goal}%;--c:var(--felt)"></i></div></div></div>
        <div data-proposal></div>
      </div></div>`;
    size($(el, '.ev-plot'), (w) => {
      const h = w < 480 ? 230 : 310,
        xt = stages.map((_, i) => i + 1);
      const { x, y, axes, band } = frame(w, h, xt, [0, 10, 20, 30, 40, 50, 60], {
        left: 38,
        right: 18,
        xf: String,
        yf: pctInt,
      });
      $(el, '.ev-plot').innerHTML = svg(
        w,
        h,
        'Recipe win rate progression',
        axes +
          band(1, stages.length, goal, 60, 'var(--chip)') +
          [
            [ref.pooled_wr, 'var(--brass)'],
            [goal, 'var(--chip)'],
          ]
            .map(([v, c]) => line(x(1), y(v), x(xt.length), y(v), c, 'stroke-dasharray="6 4" stroke-width="2"'))
            .join('') +
          path(
            stages.map((r, i) => [x(i + 1), y(r.pooled_wr)]),
            'var(--felt)',
            'class="ev-trace"',
            3.5,
          ) +
          stages
            .map(
              (r, i) =>
                mark(x(i + 1), y(r.pooled_wr), r.c, r.name + ' · ' + pct(r.pooled_wr)) +
                (w >= 560
                  ? text(
                      x(i + 1),
                      y(r.pooled_wr) - 16,
                      pct(r.pooled_wr),
                      i === 0 ? 'start' : i === stages.length - 1 ? 'end' : 'middle',
                    )
                  : ''),
            )
            .join(''),
      );
    });
    let width,
      index = 0;
    const options = all(el, 'button');
    function choose(i) {
      index = i;
      const p = plans[i];
      options.forEach((b, j) => b.setAttribute('aria-pressed', j === i));
      $(el, '[data-plan]').innerHTML =
        label(i ? 'Option B · warm start' : 'Option A · from scratch') +
        title(scheduleText(p)) +
        note(
          i
            ? 'Starting recipe · ' + pct(byId.jm_silu_100m.pooled_wr) + ' on V3_DEV'
            : 'Test whether moves stay active as shop exploration continues.',
        ) +
        (i
          ? ''
          : `<div class="ev-row ev-gap">${chip('Hypothesis · 0.45–0.75 nats', 'green')}${chip('Draft continuation gate · ≥42%', 'amber')}</div>`);
      if (!width) return;
      const { x, y, axes } = frame(width, 176, timeline(width, 200), [0, 0.01, 0.02, 0.03], {
        left: 44,
        right: 24,
      });
      $(el, '[data-proposal]').innerHTML = svg(
        width,
        176,
        'Proposed entropy coefficient',
        axes +
          plans
            .map((v, j) =>
              path(
                [0, v[2]].map((t) => [x(t), y(schedule(v, t))]),
                i === j ? 'var(--felt)' : 'var(--muted)',
                i === j ? 'class="ev-trace"' : 'opacity=".55" stroke-dasharray=".015 .012"',
                i === j ? 3 : 1.5,
              ),
            )
            .join('') +
          mark(x(p[2]), y(p[1]), 'var(--felt)', p[1].toFixed(3)),
      );
    }
    options.forEach((b, i) => (b.onclick = () => choose(i)));
    size($(el, '[data-proposal]'), (w) => {
      width = w;
      choose(index);
    });
  }

  window.initEnt100Viz = function initEnt100Viz(data) {
    const styles = {
      v3_noao200m: ['No moves · 200M', 'muted', '#cedcd3'],
      jm_silu_100m: ['JM-SiLU · 100M', 'chip', '#ff978b'],
      jm_silu_200m: ['Old 200M · coupled', 'purple', '#c7a1ff'],
      jm_silu_200m_s1: ['Old 200M s1', 'brass', '#ffdc76'],
      ent100_200m: ['Batch 0 · 200M', 'felt', '#58f2b5'],
      ent100_300m: ['Batch 1 · 300M', 'blue', '#78c6ff'],
    };
    const recipes = data.recipes
      .filter((r) => Object.hasOwn(styles, r.id))
      .map((r) => {
        const [name, c, felt] = styles[r.id],
          curves = data.training_curves[r.id];
        return { ...r, name, c: color(c), felt, curves, mean: curves ? training(Object.values(curves)) : null };
      });
    const byId = Object.fromEntries(recipes.map((r) => [r.id, r]));
    const { jm_silu_200m: old, jm_silu_200m_s1: ref, ent100_200m: b0, ent100_300m: b1 } = byId;
    ref.mean = old.curves.s1;
    const model = { data, recipes, byId, old, ref, b0, b1, goal: data.meta.red_deck_goal_pct };
    for (const [id, render] of Object.entries({
      'hero-race': race,
      scrubber: observatory,
      wakeup,
      'tug-of-war': balance,
      'macro-replay': macro,
      'next-steps': road,
    }))
      mount(id, render, model);
  };
})();
