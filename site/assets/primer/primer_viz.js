(() => {
  'use strict';

  const $ = (root, q) => root.querySelector(q);
  const all = (root, q) => Array.from(root.querySelectorAll(q));
  const seq = (n) => Array.from({ length: n }, (_, i) => i);
  const sum = (a) => a.reduce((s, x) => s + x, 0);
  const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(x, hi));
  const percent = (x) => (100 * x).toFixed(1) + '%';
  const signed = (x, n = 2) => (x > 0 ? '+' : '') + x.toFixed(n);
  const entropy = (p) => -sum(p.map((x) => (x ? x * Math.log(x) : 0)));
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  function softmax(scores) {
    const max = Math.max(...scores);
    const weights = scores.map((x) => Math.exp(x - max));
    const total = sum(weights);
    return weights.map((x) => x / total);
  }

  const green = 'var(--felt)',
    red = 'var(--chip)',
    blue = 'var(--pv-blue)',
    gold = 'var(--pv-brass)',
    purple = 'var(--pv-purple)',
    muted = 'var(--muted)',
    line = 'var(--line)';
  const heading = (k, t) => `<div><div class="pv-k">${k}</div><h4>${t}</h4></div>`;
  const note = (t) => `<div class="pv-note">${t}</div>`;
  const badge = (t, c = green) => `<span class="pv-badge" style="--c:${c}">${t}</span>`;
  const button = (t, key) => `<button type="button" data-btn="${key}">${t}</button>`;
  const tabs = (names) => `<div class="pv-row pv-tabs">${names.map(button).join('')}</div>`;
  const select = (root, i) =>
    all(root, '.pv-tabs button').forEach((b, j) => b.setAttribute('aria-pressed', i === j));
  const onTab = (root, fn) => all(root, '.pv-tabs button').forEach((b, i) => (b.onclick = () => fn(i)));
  const stats = (items) =>
    `<div class="pv-stats">${items
      .map(([k, v, c = green]) => `<div><span>${k}</span><strong style="color:${c}">${v}</strong></div>`)
      .join('')}</div>`;
  const meter = (c = green) => `<div class="pv-meter" style="--c:${c}"><i></i></div>`;
  const fill = (el, f) => (el.style.width = percent(clamp(f)));
  const cards = (hand, highlight = []) =>
    `<div class="pv-hand">${hand
      .split(' ')
      .map(
        (card, i) =>
          `<div class="pv-card ${highlight.includes(i) ? 'pv-lift' : ''}" style="color:${/[♦♥]/.test(card) ? '#b52f3b' : '#182821'}">
      ${card.slice(0, -1)}<span>${card.slice(-1)}</span></div>`,
      )
      .join('')}</div>`;
  const slider = (label, min, max, step, value) =>
    `<label class="pv-slider"><span>${label}</span><output></output><input type="range" min="${min}" max="${max}" step="${step}" value="${value}" aria-label="${label}"></label>`;
  const output = (input, text) => ($(input.parentNode, 'output').textContent = text);
  const svg = (w, h, label, body) => `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${label}">${body}</svg>`;
  const txt = (x, y, t, c = muted, anchor = 'middle') =>
    `<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${c}">${t}</text>`;
  const rule = (x, y, u, v, c = line, attrs = '') =>
    `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" ${attrs}/>`;
  const dot = (x, y, c, r = 5) => `<circle cx="${x}" cy="${y}" fill="${c}" r="${r}"/>`;
  const mark = (x, y, c) => `<g opacity=".17">${dot(x, y, c, 11)}</g>${dot(x, y, c)}`;
  const path = (points, c, attrs = '') =>
    `<path fill="none" stroke="${c}" stroke-width="3" stroke-linejoin="round" ${attrs} d="M${points.map((p) => p.join(',')).join(' L')}"/>`;
  function frame(xs, ys, format = String) {
    const scale = (ticks, a, b) => (t) => a + ((b - a) * (t - ticks[0])) / (ticks.at(-1) - ticks[0]);
    const x = scale(xs, 67, 535),
      y = scale(ys, 224, 22);
    const axes =
      ys.map((v) => rule(67, y(v), 535, y(v)) + txt(59, y(v) + 5, format(v), muted, 'end')).join('') +
      xs.map((v) => txt(x(v), 249, v)).join('');
    return { x, y, axes };
  }

  // One clock per player. Seeking and stepping always leave it paused.
  function player(root, ms, render, limit) {
    const input = $(root, 'input'),
      play = $(root, '[data-btn=play]');
    const min = +input.min,
      step = +input.step,
      end = limit || (() => +input.max);
    let id, last;
    function pause() {
      cancelAnimationFrame(id);
      id = 0;
      play.textContent = '▶ Play';
      root.classList.remove('pv-running');
    }
    function draw(n) {
      input.value = clamp(n, min, end());
      output(input, input.value + ' / ' + input.max);
      render(+input.value);
      if (+input.value >= end()) pause();
    }
    function tick(now) {
      if (now - last >= ms) {
        last = now;
        draw(+input.value + step);
      }
      if (id) id = requestAnimationFrame(tick);
    }
    function seek(n) {
      pause();
      draw(n);
    }
    play.onclick = () => {
      if (id) return pause();
      if (+input.value >= end()) draw(min);
      last = performance.now();
      root.classList.add('pv-running');
      play.textContent = 'Ⅱ Pause';
      id = requestAnimationFrame(tick);
    };
    input.oninput = () => seek(+input.value);
    seek(+input.value);
    return seek;
  }

  function loop(root) {
    const turns = [
      ['Three hearts in hand', 'Discard 3 off-suit cards', '0', 'Draw K♥, 6♥ and 3♠'],
      ['Five hearts ready', 'Play the Flush', '0', 'Score enough to clear the blind'],
      ['Big Blind cleared', 'Cash out', '+1.0', 'Enter the shop with $14'],
      ['Shop · $14 in cash', 'Buy Blueprint for $10', '0', '$4 left, Blueprint on the right'],
      ['Blueprint copies nothing', 'Move Blueprint left', '0', 'Blueprint copies the ×Mult Joker'],
    ];
    const wire = 'M80 125 V91 Q80 54 117 54 H385 Q422 54 422 91 V163 Q422 200 385 200 H117 Q80 200 80 163 Z';
    const diagram = svg(
      502,
      254,
      'The agent sends an action. Balatro returns reward and the next state.',
      `
      <path d="${wire}" fill="none" stroke="#9bd6be" stroke-width="2"/>
      <path d="M240 47l13 7-13 7 M262 193l-13 7 13 7" stroke="#fbe3a0" fill="none" stroke-width="3"/>
      <path class="pv-packet" d="${wire}" pathLength="100" stroke="#ffe6a1" stroke-width="6" stroke-linecap="round" fill="none" stroke-dasharray="2 48"/>
      ${txt(251, 34, 'Action  aₜ', '#ffdf8c')}${txt(251, 230, 'Reward  rₜ  +  next state  sₜ₊₁', '#ffdf8c')}
      ${[80, 422]
        .map(
          (x, i) => `<rect x="${x - 72}" y="87" width="144" height="79" rx="14" fill="#103c32" stroke="#c6d896"/>
        ${txt(x, 119, i ? 'Balatro' : 'Agent', '#fff9df')}${txt(x, 146, i ? 'environment' : 'π(a | s)', '#a8e2cc')}`,
        )
        .join('')}
      ${txt(251, 120, 'State  sₜ', '#cae5d2')}<text id="pv-turn" x="251" y="147" fill="#fff9df" text-anchor="middle"></text>`,
    );
    root.innerHTML = `<div class="pv-grid">
      <div class="pv-box pv-table">${heading('01 / Feedback loop', 'One decision at a time')}${diagram}
      ${slider('Turn', 1, 5, 1, 1)}<div class="pv-row">${button('Play', 'play')}${button('← Prev Turn', 'prev')}${button('Next Turn →', 'next')}</div></div>
      <div class="pv-box"><div class="pv-row pv-between"><div class="pv-k">Ante 2 · Big Blind</div><div class="pv-phase"></div></div>
        <div class="pv-deal"></div><div class="pv-score"></div>${meter(blue)}
        <div class="pv-money"></div><div class="pv-tuple" aria-live="polite"></div></div></div>`;
    const prev = $(root, '[data-btn=prev]'),
      next = $(root, '[data-btn=next]'),
      range = $(root, 'input');
    const seek = player(root, 3100, (n) => {
      prev.disabled = n === 1;
      next.disabled = n === 5;
      $(root, '#pv-turn').textContent = 'Turn ' + n;
      $(root, '.pv-phase').innerHTML = badge(['Discard', 'Flush', 'Cash out', 'Shop', 'Joker order'][n - 1], blue);
      $(root, '.pv-deal').innerHTML =
        n < 4
          ? cards(
              n === 1 ? 'A♥ Q♥ 9♥ 5♣ 8♦ 7♠ 2♣ 4♣' : 'A♥ Q♥ 9♥ K♥ 6♥ 7♠ 3♠ 4♣',
              n === 1 ? [3, 4, 6] : [0, 1, 2, 3, 4],
            )
          : `<div class="pv-jokers">${(n === 4 ? ['×Mult', 'Blueprint'] : ['Blueprint', '×Mult']).map((j) => badge(j, j === 'Blueprint' ? blue : red)).join(' → ')}</div>`;
      $(root, '.pv-score').textContent =
        (n < 3 ? '900' : '1,560') + ' / 1,200 chips' + (n >= 3 ? ' · Beaten' : '');
      fill($(root, '.pv-meter i'), n < 3 ? 0.75 : 1);
      $(root, '.pv-money').innerHTML = stats([
        ['Cash', '$' + [7, 7, 14, 4, 4][n - 1], gold],
        ['Hands', n < 3 ? 3 : 2, blue],
        ['Discards', n === 1 ? 4 : 3, red],
      ]);
      $(root, '.pv-tuple').innerHTML = turns[n - 1]
        .map((t, i) => `<div><b>${['sₜ', 'aₜ', 'rₜ', 'sₜ₊₁'][i]}</b>${t}</div>`)
        .join('');
    });
    prev.onclick = () => seek(+range.value - 1);
    next.onclick = () => seek(+range.value + 1);
  }

  function policy(root) {
    const q = [0.78, 0.7, 0.41, 0.19],
      temps = [0.1, 1, 2];
    root.innerHTML = `${heading('02 / Policy π(a | s)', 'Which move gets the most weight?')}
      <div class="pv-note">Ante 3 · Big Blind · 4,500 chips · Blueprint + Baron + Mime</div>
      ${cards('K♠ K♥ 9♦ 7♣ 7♠ 4♥ 3♦ 2♣')}
      ${slider('Curiosity / temperature', 0.1, 2, 0.05, 1)}
      ${tabs(['Greedy Eval', 'Balanced Training', 'High Exploration'])}
      ${['Discard 6 non-Kings¹', 'Play Pair of Kings', 'Play Pair of 7s', 'Skip / bad discard']
        .map(
          (a, i) => `
        <div class="pv-choice"><div class="pv-row pv-between"><b>${a}</b><span>Q = ${q[i].toFixed(2)}</span></div>
        <div class="pv-bars">${meter(blue)}<b></b><div class="pv-delta"><i></i></div><b></b></div></div>`,
        )
        .join('')}
      <div class="pv-expect"></div>${note('Blue shows π. Advantage is Q − V. The example keeps Q fixed and uses separate policy scores. ¹Discarding six takes two moves. Skip means passing up the pair.')}`;
    const range = $(root, 'input');
    function draw(greedy = false) {
      const t = +range.value;
      const p = greedy ? [1, 0, 0, 0] : softmax([1.7, 0.95, 0, -1.1].map((x) => x / t));
      const v = sum(q.map((x, i) => x * p[i]));
      select(root, greedy ? 0 : t === 1 ? 1 : t === 2 ? 2 : -1);
      output(range, greedy ? 'Greedy · top action' : t.toFixed(2));
      all(root, '.pv-bars').forEach((row, i) => {
        const a = q[i] - v,
          [bar, delta] = all(row, 'i'),
          [prob, adv] = all(row, 'b');
        fill(bar, p[i]);
        prob.textContent = percent(p[i]);
        adv.textContent = signed(a, 3);
        adv.style.color = delta.style.background = a < 0 ? red : green;
        delta.style.left = percent(0.5 + Math.min(0, a) * 0.8);
        fill(delta, Math.abs(a) * 0.8);
      });
      $(root, '.pv-expect').innerHTML = stats([
        ['V(s) = Σ πQ', v.toFixed(3)],
        ['Entropy H(π)', entropy(p).toFixed(3) + ' nats', purple],
      ]);
    }
    range.oninput = () => draw();
    onTab(root, (i) => {
      range.value = temps[i];
      draw(i === 0);
    });
    draw();
  }

  function horizon(root) {
    const presets = [0.9, 0.99, 0.997, 0.999];
    const landmarks = [
      [4, 'Next hand'],
      [18, 'Next blind'],
      [80, 'Shop payoff'],
      [300, 'Ante 8 Boss'],
    ];
    root.innerHTML = `${heading('02 / Discount γ', 'How much does a later reward count?')}
      ${slider('Discount factor γ', 0.8, 0.999, 0.001, 0.99)}
      ${tabs(['0.90 Myopic', '0.99 v3 Default', '0.997 Joker-Move Substep', '0.999 Ultra-Long'])}
      <div class="pv-kpis"></div><div class="pv-k">Reward weight · steps ahead</div>
      <div class="pv-plot"></div><div class="pv-landmarks"></div>
      ${note('Each step multiplies the remaining weight by γ. The horizon 1 / (1 − γ) sums those weights. The landmarks are examples. The substep preset applies one rate throughout for comparison.')}`;
    const range = $(root, 'input'),
      { x, y, axes } = frame([0, 100, 200, 300, 400], [0, 0.25, 0.5, 0.75, 1], (v) => v * 100 + '%');
    let current = +range.value,
      id;
    function plot(g) {
      current = g;
      const points = seq(201).map((i) => [x(i * 2), y(g ** (i * 2))]);
      $(root, '.pv-plot').innerHTML = svg(
        564,
        262,
        'Discounted value of a unit reward after up to 400 steps',
        axes +
          path([...points, [x(400), 224], [x(0), 224]], green, 'style="fill:var(--felt);opacity:.09"') +
          path(points, green) +
          landmarks
            .map(
              ([n], i) =>
                rule(x(n), 22, x(n), 224, gold, 'stroke-dasharray="3 4"') +
                mark(x(n), y(g ** n), [red, blue, purple, gold][i]),
            )
            .join(''),
      );
    }
    function draw() {
      const g = +range.value,
        from = current,
        start = performance.now();
      output(range, g.toFixed(3));
      select(root, presets.indexOf(g));
      $(root, '.pv-kpis').innerHTML = stats([
        ['Effective horizon', Math.round(1 / (1 - g))],
        ['50 steps', percent(g ** 50), blue],
        ['200 steps', percent(g ** 200), purple],
      ]);
      $(root, '.pv-landmarks').innerHTML = landmarks
        .map(([n, name], i) => badge(`${name} ~${n} · ${percent(g ** n)}`, [red, blue, purple, gold][i]))
        .join('');
      cancelAnimationFrame(id);
      if (motion.matches || g === from) return plot(g);
      function animate(now) {
        const t = clamp((now - start) / 240);
        plot(g + (from - g) * (1 - t) ** 3);
        if (t < 1) id = requestAnimationFrame(animate);
      }
      id = requestAnimationFrame(animate);
    }
    range.oninput = draw;
    onTab(root, (i) => {
      range.value = presets[i];
      draw();
    });
    draw();
  }

  // One simulated choice per run. All three policies see the same stream of deals.
  function bandit(kind) {
    let seed = 27,
      total = 0;
    function random() {
      seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
      return seed / 4294967296;
    }
    const counts = [0, 0, 0],
      estimates = [0.38, 0.15, 0.08];
    let scores = [1.6, 0, -0.5];
    return seq(201).map((n) => {
      const best = estimates.indexOf(Math.max(...estimates));
      const p =
        kind === 2
          ? softmax(scores)
          : estimates.map((_, i) => (kind === 0 ? Number(i === best) : 0.05 + Number(i === best) * 0.85));
      const state = { p, mean: n ? total / n : 0, tries: counts[1] };
      if (n === 200) return state;
      const draw = random(),
        deal = random();
      const choice = draw < p[0] ? 0 : draw < p[0] + p[1] ? 1 : 2;
      const reward = [0.38, deal < 0.74 ? 1 : 0, deal < 0.2 ? 0.4 : 0][choice];
      total += reward;
      estimates[choice] += (reward - estimates[choice]) / ++counts[choice];
      // One on-policy gradient step at ratio 1, with a decaying entropy bonus.
      const h = entropy(p);
      if (kind === 2)
        scores = scores.map(
          (s, i) =>
            s +
            0.45 *
              ((reward - 0.38) * (Number(i === choice) - p[i]) -
                (0.24 - (0.21 * n) / 200) * p[i] * (Math.log(p[i]) + h)),
        );
      return state;
    });
  }

  function explore(root) {
    const learners = [0, 1, 2].map(bandit),
      names = ['Exploit Only', 'ε-Greedy', 'PPO Entropy Bonus'];
    const colors = [red, blue, green],
      { x, y, axes } = frame([0, 50, 100, 150, 200], [0, 0.25, 0.5, 0.75, 1]);
    let active = 2;
    root.innerHTML = `<div class="pv-grid pv-wide"><div class="pv-box">
      ${heading('03 / Seeded bandit · toy simulation', 'Average return over training runs')}
      ${tabs(['Exploit Only · Zero Entropy', ...names.slice(1)])}
      <div class="pv-plot"></div><div class="pv-results"></div>
      <div class="pv-row">${button('Play', 'play')}${button('Reset', 'reset')}${slider('Training runs', 0, 200, 1, 55)}</div>
      ${note('Same deals, one choice per run. ε-greedy tries a random build 15% of the time. The PPO example isolates the entropy bonus in a single policy step. These are simulated returns, not training results.')}</div>
      <div class="pv-box">${heading('Next run / Action probabilities', 'Where will the agent spend?')}
      <div class="pv-status"></div>
      ${[
        ['Safe Pair Build', 'Steady 0.38 return. Tops out around Ante 4.'],
        ['Flush + ×Mult Build', 'Pay up front. A 74% chance of an Ante 8 win worth 1, otherwise 0.'],
        ['Wild Reroll Habit', 'A 20% chance of 0.40, otherwise 0.'],
      ]
        .map(
          ([name, desc], i) => `
        <div class="pv-build"><div class="pv-row pv-between"><b>${name}</b><strong></strong></div>${meter([gold, green, red][i])}${note(desc)}</div>`,
        )
        .join('')}
      <div class="pv-entropy"><div class="pv-row pv-between">Entropy H(π)<b></b></div>${meter(purple)}</div>
      <div class="pv-tries"></div></div></div>`;
    function draw(n) {
      select(root, active);
      $(root, '.pv-plot').innerHTML = svg(
        564,
        262,
        'Mean return through run ' + n,
        axes +
          [0, 1, 2]
            .sort((a, b) => Number(a === active) - Number(b === active))
            .map((i) => {
              if (!n) return '';
              const pts = learners[i].slice(1, n + 1).map((s, j) => [x(j + 1), y(s.mean)]);
              return (
                path(pts, colors[i], i === active ? '' : 'opacity=".6" stroke-dasharray="5 3"') +
                mark(...pts.at(-1), colors[i])
              );
            })
            .join(''),
      );
      $(root, '.pv-results').innerHTML = stats(
        learners.map((l, i) => [names[i], n ? l[n].mean.toFixed(3) : '—', colors[i]]),
      );
      const { p, tries } = learners[active][n];
      $(root, '.pv-status').innerHTML =
        active === 0
          ? badge('Stuck in Pair local optimum', red)
          : p[1] > 0.55
            ? badge('Discovered ×Mult synergy')
            : badge('Exploring the shop', gold);
      all(root, '.pv-build').forEach((row, i) => {
        $(row, 'strong').textContent = percent(p[i]);
        fill($(row, 'i'), p[i]);
      });
      $(root, '.pv-entropy b').textContent = entropy(p).toFixed(3) + ' / 1.099 nats';
      fill($(root, '.pv-entropy i'), entropy(p) / Math.log(3));
      $(root, '.pv-tries').innerHTML = note(`Tried Flush + ×Mult in ${tries} of ${n} runs.`);
    }
    const seek = player(root, 90, draw);
    $(root, '[data-btn=reset]').onclick = () => seek(0);
    onTab(root, (i) => {
      active = i;
      draw(+$(root, 'input').value);
    });
  }

  function clipping(root) {
    const presets = [
      [1.2, 1.36, 0.2],
      [-1.2, 0.66, 0.2],
      [0.8, 1.06, 0.15],
    ];
    root.innerHTML = `${heading('04 / PPO objective', 'When does a bigger change stop helping?')}
      ${tabs(['Good Move · Clipped!', 'Bad Move · Safe Cut', 'Small Update'])}
      ${slider('Advantage A', -2, 2, 0.1, 1.2)}${slider('Policy ratio r = π new / π old', 0.4, 1.8, 0.02, 1.36)}${slider('Clip range ε', 0.1, 0.3, 0.05, 0.2)}
      <div class="pv-row">${badge('– –  r × A', blue)}<span class="pv-legend"></span>${note('Horizontal axis · probability ratio r')}</div>
      <div class="pv-plot"></div><div class="pv-outcome" aria-live="polite"></div>
      ${note('The band runs from 1 − ε to 1 + ε. Clipping limits the incentive for this sample. The policy itself can still move outside the band.')}`;
    const inputs = all(root, 'input');
    function draw() {
      const values = inputs.map((el) => +el.value),
        [a, r, e] = values;
      inputs.forEach((el, i) => output(el, i ? values[i].toFixed(2) : signed(a, 1)));
      select(
        root,
        presets.findIndex((p) => p.every((v, i) => v === values[i])),
      );
      const lo = 1 - e,
        hi = 1 + e,
        c = a < 0 ? red : green;
      const objective = (v) => Math.min(v * a, clamp(v, lo, hi) * a);
      const scale = Math.max(1, Math.ceil(1.8 * Math.abs(a)));
      const ticks = seq(5)
        .map((i) => ((scale * i) / 4) * (a < 0 ? -1 : 1))
        .sort((u, v) => u - v);
      const { x, y, axes } = frame([0.4, 0.6, 0.8, 1, 1.2, 1.4, 1.6, 1.8], ticks, (v) => +v.toFixed(2));
      $(root, '.pv-legend').innerHTML = badge('━  PPO objective', c);
      $(root, '.pv-plot').innerHTML = svg(
        564,
        262,
        'PPO objective for advantage ' + a + ' at ratio ' + r,
        axes +
          `<rect x="${x(lo)}" y="22" width="${x(hi) - x(lo)}" height="202" fill="${green}" opacity=".1"/>` +
          [lo, hi].map((v) => rule(x(v), 22, x(v), 224, green, 'stroke-dasharray="4 4"')).join('') +
          path(
            [
              [x(0.4), y(0.4 * a)],
              [x(1.8), y(1.8 * a)],
            ],
            blue,
            'stroke-dasharray="6 5"',
          ) +
          path(
            [0.4, lo, hi, 1.8].map((v) => [x(v), y(objective(v))]),
            c,
          ) +
          rule(x(r), 22, x(r), 224, muted, 'stroke-dasharray="2 4"') +
          mark(x(r), y(objective(r)), c),
      );
      const clipped = objective(r) < r * a - 1e-9;
      $(root, '.pv-outcome').innerHTML =
        stats([
          ['Raw r × A', signed(r * a, 3), blue],
          ['PPO objective', signed(objective(r), 3), c],
        ]) +
        badge(
          !a
            ? 'Zero advantage · no push from this sample'
            : clipped
              ? a > 0
                ? 'Clipped · making this move even likelier earns no more.'
                : 'Clipped · cutting this move further earns no more.'
              : r < lo || r > hi
                ? 'Unclipped · a harmful change still costs the policy.'
                : 'Inside the band · the full change counts.',
          clipped ? gold : c,
        );
    }
    inputs.forEach((el) => (el.oninput = draw));
    onTab(root, (i) => {
      inputs.forEach((el, j) => (el.value = presets[i][j]));
      draw();
    });
    draw();
  }

  function families(root) {
    const data = [
      [
        'DQN',
        89,
        95,
        'Off-policy',
        'Exclude illegal actions when choosing and computing targets',
        'Moderate · replay reuses deals',
        'A fixed menu of plays and discards.',
      ],
      [
        'PPO',
        329,
        167,
        'On-policy',
        'Mask logits before sampling and scoring',
        'High · fresh games every update',
        'Play, buy and reorder with a different legal menu at each step.',
      ],
      [
        'MCTS / AlphaZero',
        235,
        119,
        'Tree search / self-play',
        'Expand legal branches only',
        'Very high · many simulations per decision',
        'Search a few close plays when the simulator can branch cheaply.',
      ],
      [
        'Behaviour Cloning',
        238,
        39,
        'Supervised demonstrations',
        'Filter predictions to legal choices',
        'Low · uses recorded actions',
        'Learn a starting policy from expert shop visits.',
      ],
      [
        'LLM Agents',
        450,
        68,
        'Prompted inference',
        'Constrain output to legal actions',
        'Low for inference · model calls cost time',
        'Explain a shop trade-off with a short action list.',
      ],
    ];
    root.innerHTML = `${heading('Algorithm families / Select a point', 'What does each method need?')}
      ${tabs(data.map((a) => a[0]))}
      <div class="pv-map"><svg viewBox="0 0 544 252" role="group" aria-label="Illustrative algorithm map">
      ${seq(5)
        .map((i) => rule(35, 21 + i * 44, 520, 21 + i * 44) + rule(35 + i * 121, 21, 35 + i * 121, 197))
        .join('')}
      ${txt(285, 239, 'Action-space flexibility →')}<g transform="translate(15,111) rotate(-90)">${txt(0, 0, 'Sample efficiency →')}</g>
      ${data
        .map(
          (
            [name, x, y],
            i,
          ) => `<g class="pv-node" role="button" tabindex="0" aria-label="${name}" style="--c:${[blue, green, purple, gold, red][i]}">
        ${dot(x, y, 'transparent', 21)}${dot(x, y, 'var(--c)', 8)}${txt(x, y + 24, name, 'var(--fg)')}</g>`,
        )
        .join('')}</svg></div>
      ${note('Illustrative positions. Efficiency here means needing fewer fresh games. Demonstrations, pretraining and search also have costs.')}
      <div class="pv-inspect" aria-live="polite"></div>`;
    const nodes = all(root, '.pv-node');
    function draw(i) {
      select(root, i);
      nodes.forEach((el, j) => el.setAttribute('aria-pressed', i === j));
      $(root, '.pv-inspect').innerHTML =
        heading('Method profile', data[i][0]) +
        ['Training', 'Action masking', 'Simulator speed needed', 'Balatro sweet spot']
          .map((key, j) => `<div class="pv-detail"><b>${key}</b><span>${data[i][j + 3]}</span></div>`)
          .join('');
    }
    nodes.forEach((el, i) => {
      el.onclick = () => draw(i);
      el.onkeydown = (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          draw(i);
        }
      };
    });
    onTab(root, draw);
    draw(1);
  }

  function reward(root) {
    const blinds = seq(8).flatMap((i) => [15, 30, 50].map((t) => 50 * i + t));
    const shops = seq(8).map((i) => i * 50 + 20);
    let mode = 2;
    root.innerHTML = `<div class="pv-box">
      <div class="pv-row pv-between">${heading('05 / Credit assignment', 'What did the shop decision earn?')}
        ${tabs(['Sparse · +1 win only', 'Naive shaped · Reward hacking!', 'Clean progress · v3 style'])}</div>
      <div class="pv-row">${button('Play', 'play')}${slider('Decision', 0, 400, 5, 200)}</div>
      <div class="pv-grid pv-wide"><div class="pv-track">
      <div class="pv-row pv-between"><div class="pv-k">Ante 1 → 8</div>${note('● Blind   ◆ Shop   ↑ Reward')}</div>
      <div class="pv-plot"></div><div class="pv-event"></div></div>
      <div class="pv-summary"><div class="pv-status"></div>
      <div class="pv-compare">Cumulative reward <b></b>${meter(gold)}</div>
      <div class="pv-compare">Blinds beaten <b></b>${meter(green)}</div>
      <div class="pv-description"></div></div></div></div>`;
    const end = () => (mode === 1 ? 300 : 400);
    function draw(n) {
      select(root, mode);
      const loss = mode === 1,
        terminal = end(),
        color = loss ? red : gold;
      const x = (t) => 21 + 1.43 * t,
        atEnd = n >= terminal;
      const cleared = blinds.filter((t) => t <= n && (!loss || t < terminal)).length;
      const shop = loss ? 'Keep the cash' : 'Buy ×Mult';
      const outcome = loss ? 'Ante 6 loss' : 'Ante 8 win';
      // γ = 1 in this finite example. Set terminal potential to zero.
      const events =
        mode === 0
          ? [[400, 1]]
          : loss
            ? seq(29).map((i) => [(i + 1) * 10, 0.05])
            : blinds.map((t) => [t, t === 400 ? 0.77 : 0.01]);
      const earned = events.filter(([t]) => t <= n);
      const rt = earned.find(([t]) => t === n)?.[1] || 0;
      const arc = `M${x(120)},155 Q${(x(120) + x(terminal)) / 2},-28 ${x(terminal)},155`;
      $(root, '.pv-plot').innerHTML = svg(
        614,
        235,
        'Run timeline from Ante 1 through Ante 8, decision ' + n,
        `
        ${seq(8)
          .map(
            (i) =>
              `<rect x="${x(i * 50)}" y="43" width="71.5" height="143" rx="4" fill="${i % 2 ? line : muted}" opacity=".08"/>` +
              txt(x(i * 50 + 25), 211, i + 1, i * 50 < n ? green : muted),
          )
          .join('')}
        ${rule(x(0), 155, x(400), 155, line, 'stroke-width="3"')}
        ${rule(x(0), 155, x(n), 155, green, 'stroke-width="4"')}
        ${events.map(([t, r]) => `<g class="${t === n ? 'pv-spike' : ''}" opacity="${t > n ? 0.18 : 1}">${rule(x(t), 147, x(t), 135 - 78 * Math.sqrt(r), color, 'stroke-width="3"')}${dot(x(t), 135 - 78 * Math.sqrt(r), color, 3)}</g>`).join('')}
        ${blinds.map((t) => dot(x(t), 155, t > n ? line : loss && t === 300 ? red : green, 5)).join('')}
        ${shops.map((t) => `<rect x="${x(t) - 4}" y="166" width="8" height="8" transform="rotate(45 ${x(t)} 170)" fill="${t <= n ? gold : muted}"/>`).join('')}
        <path d="${arc}" fill="none" stroke="${color}" stroke-width="2" opacity=".45" stroke-dasharray="5 4"/>
        <path class="pv-credit" d="${arc}" fill="none" stroke="${color}" stroke-width="3" pathLength="1" stroke-dasharray="${clamp((n - 120) / (terminal - 120))} 1"/>
        ${txt(x(120), 29, shop, color)}${txt(x(terminal), 29, outcome, color, 'end')}
        ${rule(x(n), 44, x(n), 184, blue, 'stroke-dasharray="3 3"')}${mark(x(n), 155, blue)}`,
      );
      $(root, '.pv-event').innerHTML =
        badge('rₜ = ' + signed(rt), rt ? color : muted) +
        ' ' +
        (n < 120
          ? 'The Ante 3 shop is ahead.'
          : atEnd
            ? loss
              ? 'The agent earned more reward than a win and still lost.'
              : 'The Ante 3 purchase helped beat the final Boss.'
            : `Ante 3 shop · ${shop}. The outcome is still ${terminal - n} decisions away.`);
      $(root, '.pv-status').innerHTML = badge(
        atEnd ? outcome : 'Ante ' + Math.max(1, Math.ceil(n / 50)) + ' · In play',
        atEnd && loss ? red : green,
      );
      const total = sum(earned.map((e) => e[1]));
      all(root, '.pv-compare').forEach((row, i) => {
        $(row, 'b').textContent = i ? cleared + ' / 24' : total.toFixed(2) + ' / 1.50';
        fill($(row, 'i'), i ? cleared / 24 : total / 1.5);
      });
      $(root, '.pv-description').innerHTML = note(
        [
          'Only the final win pays. The learner has to connect it to a purchase 280 decisions earlier.',
          'The toy score adds 0.05 every ten decisions for saving cash or chasing chips. The agent skips ×Mult and loses to the Ante 6 Boss.',
          'Toy potential shaping with γ = 1. Each blind adds 0.01 to potential Φ. At the end Φ resets to 0, so the win pays 1 − 0.23. The total still equals 1.',
        ][mode],
      );
    }
    const seek = player(root, 175, draw, end);
    onTab(root, (i) => {
      const n = +$(root, 'input').value,
        finished = n === end();
      mode = i;
      seek(finished ? end() : n);
    });
  }

  function combinations(root) {
    root.innerHTML = `${heading('06 / Counting choices', 'How fast does the menu grow?')}
      ${slider('Hand size', 5, 12, 1, 8)}<div class="pv-deal"></div><div class="pv-kpis"></div>
      <div class="pv-k">Ways to choose k cards</div>
      <div class="pv-hist">${seq(5)
        .map((i) => `<div><strong></strong><i></i><span>Choose ${i + 1}</span></div>`)
        .join('')}</div>
      ${note('Each subset can be played or discarded. The order you pick cards does not count here. The last total includes groups larger than five, which the game excludes.')}`;
    const range = $(root, 'input');
    function draw() {
      const n = +range.value;
      output(range, n + ' cards');
      $(root, '.pv-deal').innerHTML = cards(
        'K♠ K♥ 9♦ 7♣ 7♠ 4♥ 3♦ 2♣ A♦ 8♠ J♥ Q♣'.split(' ').slice(0, n).join(' '),
      );
      let count = 1;
      const counts = seq(5).map((i) => (count = (count * (n - i)) / (i + 1)));
      $(root, '.pv-kpis').innerHTML = stats([
        ['Subsets of 1–5', sum(counts)],
        ['Play / discard', 2 * sum(counts), blue],
        ['All non-empty', 2 ** n - 1, purple],
      ]);
      all(root, '.pv-hist div').forEach((bar, i) => {
        $(bar, 'strong').textContent = counts[i];
        $(bar, 'i').style.height = percent((0.8 * counts[i]) / Math.max(...counts));
      });
    }
    range.oninput = draw;
    draw();
  }

  function mask(root) {
    const actions = [
      ['Play 5-card Flush', 2.3, 0],
      ['Play High Card', 0.6, 0],
      ['Discard 3 cards', 1.7, 0],
      ['Buy Joker slot 1', 2.7, 1],
      ['Open Celestial Pack', 2, 1],
      ['Reroll shop', 0.4, 1],
      ['Leave shop', 1.1, 1],
      ['Pick pack card', 1.9, 2],
      ['Skip pack', 0.5, 2],
      ['Skip blind', 3.1, -1],
      ['Move Joker left', 1.6, 3],
      ['Move Joker right', 0.8, 3],
    ];
    root.innerHTML = `${heading('MaskablePPO / Legal moves', 'Where does the probability go?')}
      ${tabs(['In-Blind Hand Play', 'Shop Visit', 'Opened Booster Pack', 'Joker Reordering'])}
      <div class="pv-list"><div class="pv-action pv-k"><span>Action</span><span>Logit</span><span>Mask</span><span>π masked</span></div>
      ${actions.map(([a, l]) => `<div class="pv-action"><span>${a}</span><span>${l.toFixed(1)}</span><b></b><div>${meter()}<strong></strong></div></div>`).join('')}</div>
      <div class="pv-total" aria-live="polite"></div>
      ${note('A logit is a raw preference score. A zero mask removes that choice before softmax. This simplified menu holds scores fixed. Skip blind is legal only at blind selection.')}`;
    function draw(i) {
      select(root, i);
      const p = softmax(actions.map(([, l, phase]) => (phase === i ? l : -Infinity)));
      // Allocate leftover tenths by largest remainder so printed shares sum to 100%.
      const units = p.map((v) => Math.floor(v * 1000));
      const remainder = (j) => p[j] * 1000 - units[j];
      seq(p.length)
        .sort((a, b) => remainder(b) - remainder(a))
        .slice(0, 1000 - sum(units))
        .forEach((j) => units[j]++);
      all(root, '.pv-action:not(.pv-k)').forEach((row, j) => {
        row.classList.toggle('pv-off', !p[j]);
        $(row, 'b').textContent = p[j] ? '1' : '0';
        $(row, 'strong').textContent = (units[j] / 10).toFixed(1) + '%';
        fill($(row, 'i'), p[j]);
      });
      $(root, '.pv-total').innerHTML = badge(
        p.filter(Boolean).length + ' legal choices · ' + sum(units) / 10 + '% total',
      );
    }
    onTab(root, draw);
    draw(0);
  }

  function split(root, left, right) {
    root.innerHTML = '<div class="pv-grid"><div class="pv-box"></div><div class="pv-box"></div></div>';
    const [a, b] = all(root, '.pv-box');
    left(a);
    right(b);
  }
  const modules = {
    loop,
    bellman: (r) => split(r, policy, horizon),
    explore,
    ppo: (r) => split(r, clipping, families),
    reward,
    actions: (r) => split(r, combinations, mask),
  };
  window.initPrimerViz = () => {
    Object.entries(modules).forEach(([name, mount]) => {
      const root = document.getElementById('pviz-' + name);
      if (!root || root.dataset.pvReady) return;
      root.classList.add('pv');
      mount(root);
      root.dataset.pvReady = 'true';
    });
  };
  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', window.initPrimerViz, { once: true });
  else window.initPrimerViz();
})();
