# Advisor round: what to do now, and a from-scratch agent on the Rust jackdaw? (31 Oct 2026)

Fresh advisor (Claude Fable); no part in the upgrade, the measurement or the earlier advisor rounds. Read:
AGENTS.md, `rust_speed_measurement.md`, `advisor/rust_port_decision.md`, `jackdaw_upgrade_facts.md` section 8, the
campaign log `jackdaw_upgrade_campaign.tsv`, the README results table, the lab notebook (run04, run05), the main
checkout's `handoff.md` (shop01), the box state (`systemctl --user`, `uptime`, `logs/jdu_queue.log`), and upstream's
own training demo at `~/.cache/jdrust/src/examples/` (README, `config.json`, `eval_results.json`,
`learning_curve.csv`). Read-only; nothing run, nothing edited but this file.

## Decision needed

- **Q1, what now?** Options: (a) finish the upgrade, then shop01 on Python 42404f6, Rust stays a watch item;
  (b) pause for a Rust line; (c) both at once. **Recommendation: (a)**, plus one hour to file the upstream API issue.
- **Q2, start a from-scratch Rust training in parallel now?** Options: yes now / no / a small pilot later.
  **Recommendation: no, not now and not in parallel.** If the owner wants the Rust question answered with a run rather
  than a model, a **time-boxed pilot R0 (6 box-hours, pre-registered, measurement only)** fits in shop01's tooling
  days, when the box is idle; section 4 gives it exactly. It is not a route to the win rate.

## 1. Q1: the verdict in plain language

The project's aim is the win rate at Red Deck, White Stake. Today's numbers: about 1% of panel games won with the
scripted shop C behind any good hand player (run07 + C 11 of 3,600; ft01@1M + C 4 / 2 / 4 of 300), about zero wins
with a network's own shop, and even the best component the project owns, the lookahead teacher with shop C, won 2 of
300 (13.1 blinds). So two things are true at once: the shop is the biggest known limiter (own shop 2.7-7.7 blinds vs
11 with C, and no own-shop wins), and even fixing the shop to C's level gives about 1% wins. The 50% bar is far, and
no component in hand today reaches it. The plan should therefore (i) take the shop out of the way, which is shop01,
and (ii) afterwards raise the ceiling of hand play and shop play together, which means stronger teachers or search,
not more PPO steps on the same observation.

Ordering, from this evidence:

1. **Finish the upgrade (JOB 1) as planned.** The replays are at the +C stage (`shop_run07.log` started 14:05Z;
   the remaining queue is run08 / gapw01 / slot01 / ft01@1M + C, then the full suite). Every replayed row so far was
   bit-identical or within noise, which is the best outcome: the Python 42404f6 engine is a free 1.3x on the
   shop-in-the-loop lane and 2.1x per scoring. Then the pin switch, main `.balatro` rebuild and merge with the owner's
   sign-off, as the standing instruction says.
2. **Hand the box to shop01**, the queued L2 experiment. Its pre-registration is still to be written and frozen by a
   fresh advisor; its tooling is one to two days of CPU-light work. It is the right next experiment for the aim: the
   first agent that wins runs without a script, and it answers whether shop C's job can be cloned at all.
3. **Rust: no port, no parallel training line.** Agree with the earlier advisor's no-go and its conditions; nothing in
   the evidence since (the upstream demo, below) argues the other way. Do the two cheap things: file the upstream issue
   (hand setter, RNG-controlled preview) and let the queued `jdu-vector` rerun record the unpinned vector-env number.
   The one Rust action worth box time is the pilot in section 4, and only in idle hours.
4. **After shop01, plan for the ceiling.** Whatever shop01 reads, the next question is how to get a teacher or search
   that wins more than 1% with its own shop; that is where a fast engine with a cheap hypothetical state would matter
   most (lookahead-style search is 88% scoring). The upstream API request is therefore the highest-leverage Rust move
   the project can make now; it costs an hour and may turn a 2x into a 5x where it counts.

## 2. Q2, part one: would a from-scratch Rust agent play better?

Almost certainly not, and the project already has the evidence. Every from-scratch agent that saw only the engine's
own observation plateaued low; every gain came from a feature or a script:

| Agent (what it saw) | Blinds / run | Wins |
|---|---|---|
| run04, jackdaw's observation + full action table, 2M, 3 seeds | 3.95 +/- 0.23 | 0 |
| run05r, plus the hand summary, 5M, 3 seeds | 5.15 +/- 0.39 | 0 |
| run06 / run07, plus the (honest) scored menu, 5M | 7.8 | 0 |
| run07 + scripted shop C (no training) | 11.2-11.7 | 11 of 3,600 |
| lookahead teacher + C (no training) | 13.1 | 2 of 300 |
| **upstream's own demo on Rust 0.2.2**: MaskablePPO, `BalatroVectorEnv`, 32 envs, **30M steps**, 256x256, shaped reward, 1,000 test seeds (`examples/results/eval_results.json`) | **4.52 +/- 0.13 greedy, 4.18 sampled** | **0 of 1,000** |
| upstream's hand-written `smart_agent`, same seeds | 5.38 | 0 |

The last two rows are the direct answer to "would raw speed and a fresh start on Rust improve gameplay". Upstream
trained six times run07's step budget on the fast engine and got a run04-class agent: below its own heuristic, no
wins, and the curve gaining about 0.3 blinds over the last 10M steps (`learning_curve.csv`: train 3.47 at 10M, 4.10 at
30M). Different rules, so not a panel number, but the shape is the same one this project saw in runs 02-05: a plain
observation plateaus at 4-5 blinds, and more steps buy very little. The jump from 5 to 8 came from the scored menu,
from 8 to 11 from the shop script, from 11 to 13 from search. None of those exists on Rust, and the measurement note
shows the two that matter most (shop C, the lookahead) would be no faster there with today's API because they need a
cheap hypothetical state that Rust does not offer. So a Rust-native from-scratch agent would start at the bottom of this
table and, on the evidence, stay there. Expected win rate: 0%.

Two further points the owner should weigh:

- **Its numbers would stand alone.** Action set v2, rule fixes and a new sampler mean no Rust number is comparable with
  any panel row; it would need its own random, `smart_agent` and ideally greedy/lookahead baselines on Rust, none of
  which exist but the first two. That is a second results page, not a row on this one.
- **Reward and loophole scrutiny would start over.** Upstream's demo reward sets `loss=0` to stop stalling and relies
  on a 10-free-move cap; this project masks idle actions and treats stalling as a failure. A Rust line would have to
  redo that work under this project's rules (no strategy in the reward, no loopholes) before any number counted.

## 3. Q2, part two: would it train faster in practice?

Per step, yes, and by more than the earlier note's 2x ceiling suggests, but the gain lands on the agents that do not
win.

- **Raw env:** Rust's Gym env 25k steps/s in our loop, 68k in upstream's, on one core here; the Python 42404f6 plain
  env 2,269. About 11-30x.
- **Through SB3 with our current loop** (8 subprocess envs, mask round trip per step): 0.56 ms of the 1.11 ms per agent
  step is policy forward + mask round trip + SB3 bookkeeping + PPO update (the audit's split, divided by 8 envs). That
  caps our structure at about 1,800 steps/s however fast the env is, so about 2x over run07's 899. Half of each step
  is PPO overhead no engine touches.
- **Through SB3 with upstream's `BalatroVectorEnv` adapter** (`examples/balatro_sb3.py`: 32 envs in one process, 2
  env threads, same-step autoreset, masks answered from the vector env, no pipes): upstream reports 30M steps in 40
  min on a Ryzen 9 9950X3D with 6 torch threads, about **12,500 steps/s including training**. The 1,800 ceiling does
  not apply to that structure: batching 32 envs amortises the policy forward and the bookkeeping, and the mask round
  trip disappears. On this laptop (its engine timings were 2-3x upstream's desktop, governor `powersave`) a fair guess
  is **4,000-6,000 steps/s**, i.e. 30M steps in about 1.5-2 h, but that is a guess until it is measured here; the queued
  `jdu-vector` rerun measures the env only, not the training loop.
- So for a plain-observation agent, Rust + the vector env is roughly 5-7x faster per step than run07's recipe on
  this box. For the recipes that produced the project's good numbers it is no faster (shop C and the lookahead are
  hypothetical-state bound, section 6.2-6.3 of the measurement note), and the honest menu would have to be re-written
  against the `Game` API first.

Speed is real; it buys more steps of the kind of training that has already shown its plateau.

## 4. Q2, part three: in parallel on this box? No. A pilot in idle hours? Possibly.

**Not in parallel now.** The box is 8 cores, 14.5 GB; the replay queue runs 6 workers (load 3.6-6.4 at the time of
writing, 20 a few minutes earlier), about 12 h remain, and after that shop01 needs the box for its label-collection
smoke and three seeds (about 10 h). A training job beside the replays slows both, invalidates every timing taken
beside it (the protocol's rule, and the measurement note's conditions), and breaks the "one thread owns the box" rule
that has kept the campaigns clean. The replays' *results* are deterministic, so contention would not corrupt them, but
the +C panels would finish later and shop01 would start later; the project would trade a measured win-rate experiment's
schedule for a run the evidence says will not win.

**A time-boxed pilot R0, only if the owner wants the Rust question closed with a measurement rather than an argument.**
It fits the gap when shop01's thread is writing tooling and the box idles (one to two days, by the handoff's estimate),
with shop01's thread as the box owner granting the slot and no overlap with any panel. Pre-registered before launch
(a fresh advisor freezes it, per the standing instruction), and written up as a measurement, not an experiment toward the
aim.

- **What:** upstream's `examples/train_maskable_ppo.py` unchanged, on the Rust 0.2.2 wheel venv (`py-rust022`, plus the
  `train` group), on this box: **3 seeds x 10M steps**, torch threads 6, env threads 2 (upstream's settings), then
  `evaluate_agents.py` on upstream's 1,000 test seeds for each seed, random and `smart_agent` alongside. No project
  code touched; outputs under `runs/rust_pilot/` and a note under `notes/decisions/`.
- **Cost:** if upstream's 12,500 steps/s becomes 4,000-6,000 here, 10M steps is 30-45 min per seed; three seeds plus
  evaluation about 2-3 h. **Cap at 6 box-hours**; if seed 1 has not finished 10M in 2 h, stop and record the
  steps/s as the result.
- **What it measures (primary):** (1) end-to-end steps/s of Rust vector env + SB3 MaskablePPO on this box, which
  replaces the modelled ceiling and tells the conditional-port decision what raw speed is actually available; (2)
  blinds per run and win rate at 10M of a plain-observation from-scratch agent on v2 rules, with upstream's 30M
  result and `smart_agent` as reference, three seeds so the spread is known.
- **Pre-registered prediction:** 3.5-5 blinds per run at 10M (upstream's curve reads 3.9 greedy at 10M), 0 wins, all
  three seeds below `smart_agent`'s 5.38. **Reading rule:** if any seed reaches 8 blinds or any win at 10M, the
  plain-observation plateau is not what the project believed and the Rust question reopens with a different
  weight; otherwise the pilot confirms section 2 and the Rust decision stays "conditional on the upstream API", with
  the measured steps/s on record and two Rust-side baseline rows (random, `smart_agent`) already banked for a future
  port.
- **What it would not tell us:** anything about the win rate the project is chasing, about shop01, or about how
  the honest menu, shop C or the lookahead would fare on Rust (those need the API or a port).

If the owner does not need that number, skip R0 and spend the hours on shop01; nothing in the current plan depends on it.

## 5. What NOT to do

- Do not launch a Rust training beside the replays or beside shop01's units. One job at a time on this box; timings
  beside another job are invalid and the protocol's box ownership is the reason the campaigns have stayed honest.
- Do not port the honest menu, discard menu, shop C or the lookahead to Rust 0.2.2 now. The measurement shows the
  shop-in-the-loop and teacher paths are no faster without a hand setter and RNG control; the port is weeks of agent
  time during which no experiment runs.
- Do not treat a Rust agent's blinds or wins as comparable to any panel row, or put them in the results table beside
  ca0c061 / 42404f6 numbers. Different rules; it needs its own baselines and its own page section.
- Do not let "it trains 30M steps in two hours" become the hypothesis. More steps on the plain observation is the
  one thing the project has tested most and found a plateau every time (runs 02-05 here, upstream's own 30M).
- Do not add strategy or stall-avoidance to the reward to make a Rust agent work (upstream's `loss=0` and its
  free-move cap are its answer to stalling; this project's answer is masks). A pilot that needs reward tuning to run
  cleanly has already told us something and should stop there.
- Do not reopen the port because engine-only or vector-env benchmarks get faster. Only a cheap faithful hypothetical
  state (upstream API or a sub-100 us route from the proposed half-day spike), a learned shop that takes C out of the
  loop, a Rust-only rule fix that matters, or the Blue Deck re-baselining change the answer.

## 6. Checks made here

- Upstream demo numbers read from `examples/results/eval_results.json` (ppo_greedy 4.518 +/- 0.125 sem, win_rate 0.0,
  1,000 episodes; smart 5.379; random 0.001) and `config.json` (30,007,296 steps, 32 envs, action_version 2); the
  "40 min on 6 threads" and the 9950X3D are README statements, not measured here.
- Project history from the README table (run04 3.95 +/- 0.23 at 2M; run05r 5.15 +/- 0.39 at 5M; run07 7.76 +/- 0.12;
  run07 + C 11.21 / 11.74 / 11.38 with 11 wins in 3,600; lookahead + C 13.09 +/- 0.49, 2 wins) and the ft01 handoff
  (4 / 2 / 4 wins of 300 with C; shop01 cost about 10 box-hours plus one to two days of tooling).
- SB3 overhead split (0.56 of 1.11 ms) and the 1,800 ceiling recomputed from the measurement note's section 6.1; the
  12,500 steps/s is 30.0M / 2,400 s. The 4,000-6,000 guess for this box applies the 2-3x engine-timing ratio between
  this laptop and upstream's desktop; it is labelled a guess.
- Box state at 22:17 SGT: `jdu-queue` and `jdu-vector` active, load 3.61 / 6.42 / 20.64, 9 GB available; queue at the
  run07 + C panel (14:05Z), with run08 / gapw01 / slot01 / ft01@1M + C and the suite still to run.

VERDICT: Finish the jackdaw 42404f6 upgrade as planned (replays, suite, pin switch, merge with the owner's sign-off), hand the box to shop01 (L2, the queued next experiment), keep Rust 0.2.2 as a conditional watch item with no port, and spend one hour filing the upstream issue for a cheap hand setter plus RNG-controlled previews, which is the only Rust change that would speed up the shop-in-the-loop and teacher recipes where the project's gains come from.

Q2: No. Do not start a from-scratch Rust training now, and never in parallel on this one box. It would train about 5-7x faster per step than run07 through upstream's vector-env adapter (upstream: 30M steps in 40 min on a desktop; a guess of 4,000-6,000 steps/s here, unmeasured), but the evidence says it would not play better: every plain-observation from-scratch agent plateaued at 4-5 blinds with zero wins, including upstream's own 30M-step MaskablePPO on Rust (4.5 blinds, 0 of 1,000 wins, below its hand-written heuristic), while this project's gains came from the scored menu, shop C and the lookahead, none of which exist on Rust and two of which would be no faster there without new API. Its numbers would not be comparable with any panel row. If the owner wants the question closed by measurement, run pilot R0 only in shop01's idle tooling days: upstream's demo script unchanged, 3 seeds x 10M steps, cap 6 box-hours, pre-registered prediction 3.5-5 blinds and 0 wins; it yields the real steps/s of Rust + SB3 on this box and two Rust-side baseline rows, and reopens the Rust question only if a seed reaches 8 blinds or a win.
