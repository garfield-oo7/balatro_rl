# Advisor round: port to the Rust jackdaw 0.2.2? (31 Oct 2026)

Fresh advisor (Claude Fable); no part in the measurement. Read: `rust_speed_measurement.md` (Opus measured, Sol checked
over two rounds), `jackdaw_upgrade_facts.md` sections 7-10, AGENTS.md, the campaign log
(`jackdaw_upgrade_campaign.tsv`), `advisor/gapw01_closeout.md`, `ft01_facts.md` section 6, the ft01 campaign log's
tail, the speed audit in `linux_dev_box_audit.md`, the bench scripts and every raw output under
`rust_speed_bench/outputs/`, and the Rust source and docs at `~/.cache/jdrust/src` (`debug.rs`, `game.py`,
`builder.py`, `docs/api.md`, `docs/snapshot-schema.md`). Read-only; nothing run, nothing edited but this file.

## Decision needed

- **Port to Rust 0.2.2 now?** Options: go / no-go / conditional. **Recommendation: no-go now; conditional later**
  (the conditions in section 4). Finish JOB 1 (Python 42404f6), train on it, and spend one small effort on the
  upstream API question instead of a port.
- **Open the upstream conversation?** Options: file an issue proposing a cheap hand setter and RNG control for
  previews / do nothing. **Recommendation: file it** (about an hour; section 3). It costs nothing to wait for and it is
  the one thing that turns a Rust port from "no faster" into "about 4x" for the shop-in-the-loop recipes.

## 1. The recommendation in plain language

The Rust engine is very fast at the thing it was built for: playing one hand on one game. Through Python it scores a
hand in about 27 us against about 310 us on the Python 42404f6 engine (11x) and about 650 us on ca0c061 (24x). The
plain Gym env steps about 11x faster (25k vs 2.3k steps/s).

Our training does not spend its time there. Where ft01 spends its time (profile, `ft01_facts.md` section 6): shop C
79%, the discard menu 13%, the network 3%, the PPO update 4%. Shop C and the discard menu are *our* Python code,
and what they do is not "score the hand on the table": they build about 52,000 hypothetical states per 1,024 steps
(other jokers, sampled hands) and score each. On the Python engine a hypothetical state is a list assignment on a
pickled copy (about 70 us). On Rust 0.2.2 there is no call that sets a hand; the only public route is "export a
snapshot, edit it, load it", about 1.84 ms, 25x slower than the Python copy. So the modelled shop C on Rust is about
103 s per 1,024 steps against about 65 s modelled (and 136 s measured on ca0c061) on Python. The lookahead teacher
comes out the same way: about 1.95 s per decision against 1.41 s measured. The Rust engine is faster per scoring and
slower per hypothetical state, and we do far more of the second than the first.

For the plain run07 recipe (honest menu, no shop in the loop) Rust would help: about 1.6x, ceiling 2x while SB3's
subprocess loop stays, because 0.56 ms of each 1.11 ms step is SB3 and the network, which no engine touches.

Against that gain the port is a rewrite of every piece of project code that touches game state (section 5), a new
game with a new action set and changed rules under which no earlier panel number survives, and the retraining of every
network. A 1.6x on run07 and nothing on ft01 does not pay for that today. The owner's aim is the win rate, and the
project's own analysis says the wins need the shop learned (L2, L3); the next experiments are about the shop and the
teacher, which is exactly where Rust 0.2.2 is no faster.

The one real argument for porting is not speed: the Python engine is now unmaintained upstream (0.2.x deleted it), so
rule fixes land only in Rust. That argues for porting *eventually*, at a point of the project's choosing (section 4),
not now, and not while the API needed for our teacher and shop does not exist.

## 2. Checks of the note's main claims against the outputs and code

Checked line by line, light reads; everything below reproduced unless flagged.

| Claim | Checked against | Result |
|---|---|---|
| perf.rs engine times (8.44 / 0.91 / 2.37 / 5.24 / 4.40 / 3.07 / 2.09 / 0.088 us) | `cargo_perf_1.log` | match exactly |
| Rust `preview_play` flush 26.6-30.5 us; clone 1.55-1.73 us; wheel = local within 2.5 us | `micro_rs_{wheel,src}_1.json` | match (wheel 26.64, local 29.14; clones 1.55 / 1.61) |
| Python 42404f6 flush 310-316 us, ca0c061 647-715; copy 72 / 76 us | `micro_py_*_1.json` | match (309.7 / 715.5; 72.4 / 76.2) |
| Same totals both engines (1,955 / 128 / 128); Bloodstone differs (3,782 vs 3,081) | both json files | match |
| Env medians: Python base 2,269, run07 813, run10 112; Rust 25,214 | `env_only.jsonl` (3 reps each) | match; run10 is noisy (94-119), as the note says |
| PPO run07 786/859/872 vs 880/899/993; ft01 25 vs 32 | `ppo_run07.txt`, `ppo_ft01.txt` | match; the load rose from 1.8 to 9 across the six run07 reps (the workers themselves), so the +5% is soft either way |
| Hypothetical state: to_dict 1.51 ms, clone+replace_state 1.82 ms, swap 3.46 ms, debug_add 4.2 us, fresh board 32 us | `micro_rs_state_paused.json` | match (n = 300, spreads under 6%) |
| No setup op sets the hand (`force_boss`, `action`, `add`, `set`) | `debug.rs` 322-380 | confirmed; `set` covers dollars, chips, hands_left, ante only |
| `preview_play` clones and runs a real `PlayHand` (real RNG) | `game.py` 334-342 | confirmed |
| Snapshot carries the RNG (`seed`, `hashed_seed`, `streams`) | `docs/snapshot-schema.md` 58, 181-184 | confirmed; so RNG control is possible, but only via the 1.8 ms snapshot route |
| Section 6 arithmetic (103 s / 1.95 s / 1,786 steps/s) | recomputed here | 52,000 x 1.84 ms = 95.7 s + 6.4 s = 102 s; 902 x 1.84 ms + 4,432 x 28 us = 1.78 s + other = 1.95 s; 1 / 0.56 ms = 1,786 |
| Audit split "0.56 ms no engine touches" | `linux_dev_box_audit.md` 125-131, divided by 8 envs | 0.094 + 0.0375 + 0.19 + 0.244 = 0.565 ms, confirmed |

Flags, none of which changes the direction:

1. **The ft01 comparison's Python side is modelled, and generous to Python.** "Shop C about 65 s on 42404f6" assumes
   the 2.1x per-scoring gain carries fully into shop C. The measured ft01-style lane gained 1.28x (25 -> 32 steps/s).
   If shop C's real gain is nearer 1.3x (about 105 s), Rust's public route (103 s) is *even* with Python, not slower.
   The honest statement is "no gain without new API, somewhere between a little slower and even". The note's section 9
   already says "no faster, likely slower"; I would drop "likely slower".
2. **A cheap route the note measured but did not model: a fresh board per sampled hand.** `GameBuilder(...).select_blind()
   ... .build()` with five jokers costs 32 us, and a different seed deals a different hand. For shop C's "sample hands
   from the deck for a candidate joker set", one builder call per sample (32 us) plus `preview_play` (27 us) would be
   about 60 us per hypothetical state against 1.84 ms, and would make shop C about 3 s of 52,000 states instead of
   96 s, close to the "new API" scenario. Caveats that stop me from counting it: the builder deals from a standard
   deck, so modified decks (enhanced, destroyed or added cards, common past Ante 2) would be wrong; `builder.card()`
   exists (`builder.py:73`) but adds rather than replaces; the lookahead needs the *actual* remaining deck, not a fresh
   one; and the RNG for the bounds is still uncontrolled. It is the first thing a spike should test (section 3).
3. **The ft01 profile is ca0c061, 1 env, pool 0; the lane number is 8 envs, pool 4.** The note says so. The 4x
   "with new API" carried to the lane (about 130 steps/s) is a modelled number resting on a modelled number; treat it
   as "several times", not 4.
4. **`BalatroVectorEnv` is unmeasured** (first run pinned to one core; rerun queued as `jdu-vector`). The run07 ceiling
   of 2x holds for SB3's subprocess loop; a Rust vector env could move some of the 0.56 ms, but only if our menus and
   masks ran inside it, which is a second port on top of the first.
5. **Section 3's 11x is per scored hand on one 5-joker board at Ante 1.** Longer games have more jokers and more
   expensive scorings in both engines; the ratio was not measured there. The direction is safe, the factor is not.
6. One wording point: section 4 calls the plain Python env "our `make_env`"; `env_only.jsonl` labels it `base`. Fine.

Nothing in the note is wrong in a way that would flip the decision. The two fact-finders did their job.

## 3. Cheapest next steps if the owner wants the speed

In order of cost; each one is cheaper than the port and tells us whether the port is worth it.

1. **Take the 42404f6 gains (already in flight, JOB 1).** +28% on the ft01-style lane, +5% on run07, 2.1x per scoring,
   measured. No code change beyond the pin switch. Do this first regardless.
2. **Spend the shop-C budget on our own code, not the engine.** Shop C and the lookahead do about 4.3-4.9 scorings per
   hypothetical state and 52,000 states per 1,024 steps. The cheapest speedups the measurement points at are on the
   Python side: fewer sampled hands per candidate (a variance-vs-cost trade the project controls), caching boards
   across candidates, more pool helpers (pool 0 -> 4 already gave 16 -> 29 steps/s). These keep the panel's arm C
   bit-identical only if sampling counts are unchanged, so any change to sampling is a new arm, pre-registered. None
   of this needs Rust.
3. **File one upstream issue (about an hour).** Ask for: (a) a cheap hand setter on `Game` (or
   `preview_play(cards, hand=...)`), target a few microseconds like `debug_add`; (b) an RNG option on `preview_play`:
   an independent stream, and fixed "best" / "worst" outcomes for probabilistic jokers, which is what our
   `Scorer.bounds` does; (c) optionally a pure `score_hand(cards, jokers, state)` that needs no game. Attach the
   measurement: 1.84 ms per snapshot state vs 27 us per preview, and the 52,000-states-per-1,024-steps workload. The
   upstream author already wrote `preview_play`, `debug_add` and a snapshot schema for exactly this kind of use, so
   the ask is in the spirit of the API. Acceptance unknown; the cost of asking is near zero and it is reusable for
   the community (goal 3).
4. **A time-boxed spike, half a day, no project code touched**, in `~/.cache/jdrust/bench/`: measure (i) the
   `GameBuilder`-per-sample route of flag 2 against shop C's real sampling on a few recorded boards (standard deck
   only), (ii) the private `_g.replace_state(serialized)` route Sol found (1.3 ms, indicative), (iii) whether an edited
   snapshot's `rng.streams` gives independent previews. Output: one table, "cost per hypothetical state by route" and
   "faithful to Python's semantics: yes / no / partly". If (i) comes in under 100 us *and* the deck caveat has an
   answer, the shop-C arithmetic flips to about 3-4x without any upstream change, and the port question reopens.
5. **Rerun `BalatroVectorEnv` unpinned** (already queued). Record it; it only matters once the loop is Rust-side.

## 4. What would change the answer (the conditions for "go")

Any one of these would make me recommend scheduling the port; two together would make it urgent.

- **Upstream ships a hand setter and RNG control** (or the spike finds a faithful sub-100 us route). Then ft01-style
  training is modelled at several-x and the lookahead teacher at 4-5x, which cuts teacher-data generation and the
  step-0 panel from hours to tens of minutes. That is the condition that matters most for the current direction
  (teachers and the shop).
- **The project reaches L2/L3 with a learned shop**, so shop C leaves the training loop. Then the step is "plain env +
  menus + network" and looks like run07, where Rust is 1.6-2x today and more with a vector env. At that point the
  rewrite is also smaller (less shop-C code to port faithfully).
- **A rule fix in Rust that the Python engine lacks turns out to matter for Red Deck wins**, or a jackdaw bug we hit is
  fixed only in 0.2.x. The Python engine is frozen upstream; the longer the project stays on it the more it owns the
  engine's bugs. Watch the Rust CHANGELOG at each upstream release; the `reevaluate` tooling built in JOB 1 is what
  would show a rule change's effect.
- **A natural reset point**: the move to Blue Deck (owner's 50%-twice rule) already breaks every panel comparison; if
  Rust is ready by then, doing the engine move and the deck move in one re-baselining is cheaper than two.

What would *not* change the answer: the engine-only benchmarks getting faster, upstream's 180k steps/s, or a faster
`BalatroVectorEnv`. None of those touch the 92% of ft01 that is our hypothetical-state work.

## 5. What the port would cost, in plain terms

**Rewrite.** Rust 0.2.x deletes the Python engine modules our code imports (scoring, hand_eval, rng, card,
card_factory, game, economy, blind, hand_levels, data) and replaces the mutable `raw_state` dict with a `Game`
object. Every module that reads or copies game state goes: `pure_score` (the frozen scorer that entry 19 built so the
menus never touch the live game), `hand_features`, `honest_view`, `discard_menu`, `scripted_shop` (shop C, about 1,000
lines, bit-identity tested against the panel), `baselines` (the lookahead teacher), `failure_analysis`,
`board_matched`, and `balatro_wrappers` with its `_card_actions` seam and masks. The action table is version 2
(RerollBoss, BuyAndUse, joker reorder, a 10-free-move cap), so the 640- and 452-action menus, the slot head and the
mask tests are redesigned, not translated. Estimate: a multi-week agent campaign with a parity harness of its own,
during which no experiment runs on the box.

**Re-measure.** Seeds play different runs under 0.2.2 (new sampler, rule fixes), so no panel number crosses the move:
every baseline (random, greedy, lookahead with and without shop C), every recipe's rows, the 11 run07 + C wins, the
step-0 panel (which took 22,309 s wall on 8 workers for ca0c061) are re-measured before any new recipe can be judged.
The results page, `data/`, the fixtures (`tests/fixtures/<commit>/`) and the lab notebook get a hard version break, as
the JOB 1 tooling now anticipates but at larger scale. The speed itself must be re-measured end to end: every number
in section 6 of the note is a model.

**Retrain.** Every trained network meets a new observation encoding and action table; none of run07 to ft01 loads.
The teacher pipeline (teacher01 data, BC, the fine-tune chain gapw01 -> ft01) restarts from the lookahead on the new
rules. At today's speeds that chain was weeks of box time; the Rust speedup that is supposed to pay for it is the part
that does not exist without the upstream API.

**Risk.** Two engines' worth of bugs for a while; the Bloodstone board already shows that "same board" does not mean
"same number" once RNG jokers are involved, and faithful bounds are the thing Rust cannot do today.

## 6. Where this leaves the project

Finish JOB 1 on Python 42404f6 (replays, suite, pin switch after ft01's close-out and the owner's merge sign-off),
train the next experiment on it, and file the upstream issue. Put the Rust question on the handoff's watch list with
the four conditions above, and re-ask it at the first of: upstream replies, the spike's table, or the L2 move. Record
this in the campaign log as the JOB 2 outcome: measured, decided no-go now, conditions written down.

RECOMMENDATION: NO-GO now on porting to Rust jackdaw 0.2.2; CONDITIONAL later. Rust is 11x faster per scored hand but 25x slower per hypothetical state (no hand setter, no RNG control), so ft01-style training and the lookahead teacher come out no faster, between slightly slower and even, while the plain run07 recipe gains about 1.6x (ceiling 2x). That does not pay for rewriting every state-touching module, re-measuring every panel number under new rules, and retraining every network. Take the measured 42404f6 gains now, file one upstream issue asking for a cheap hand setter plus RNG-controlled previews, and run a half-day spike on the GameBuilder-per-sample and private-serialized routes. Reopen when upstream (or the spike) gives a faithful sub-100 us hypothetical state, when shop C leaves the training loop (L2 with a learned shop), when a Rust-only rule fix matters, or at the Blue Deck re-baselining.
