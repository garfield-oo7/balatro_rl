# Handoff (written 31 Oct 2026, about 21:30 SGT, by the ft01 thread; box section updated 1 Nov by the upgrade thread)

Follow `notes/campaign_protocol.md`. The previous experiment, ft01, is closed: campaign log
`notes/decisions/ft01_campaign.tsv` (read its last 30 rows), notebook entry 36, README row, close-out advisor note
`notes/decisions/advisor/ft01_closeout.md`, trail review `notes/decisions/trail_review_ft01.md`.

**The jackdaw upgrade is done and the box is free** (upgrade thread, 1 Nov 2026 SGT). Main now pins jackdaw 42404f6
and main's `.balatro` holds it (merge commit db94703, notebook entry 37, `notes/decisions/jackdaw_upgrade_campaign.tsv`).
The replay changed no conclusion: from run07 on every game is identical except one extra win for gapw01_s2 + C (Amber
Acorn). Reference rows on 42404f6 are in `data/jackdaw_42404f6/`: every plain row, and shop C for run07, run08, gapw01,
slot01 and ft01 @1M. Compare new agents only with 42404f6 rows. Not on 42404f6 yet: the lookahead + C and greedy + C
panels (about 6 h; `failure_analysis.py` still pairs its step-0 lookahead with ca0c061 and prints a caveat), so run that
panel first if shop01's readouts need it.

## Heartbeat
ft01's heartbeat (T3 scheduled task `scheduled-task:command:mcp:714b7482-e9f8-46dd-b19a-f527070c09a9:schedule-task:ft01-heartbeat-2026-10-31`)
is **deleted** at this close-out: it woke only the ft01 thread. The next thread arms its own when it launches its
first unit (protocol step 3).

## Next experiment: shop01 (not yet pre-registered; queued until after the upgrade)
Chosen by a fresh advisor: `advisor/ft01_closeout.md` section 3 (read it first; its numbers were checked in the ft01
log row "close-out advisor round"). L2: teach the network shop C's job. Start from `runs/ft01_sK/ckpt/ppo_1000000_steps.zip`
(rows `ft01_sK@1M`). At every shop and pack decision the student reaches, record shop C's choice (DAgger; C is free
to query), and clone those choices into the shop actions while holding hand play near its start. Primary sketch:
`shop01_sK` own shop minus `ft01_sK@1M + C`, non-inferiority at -1.0 (REACHES C / FAILS / no measured reading). The
headline beside it is the own-shop win rate (aim: first agent to win runs with no script, about 1%). Cost is a guess:
about 10 h of box time for three seeds plus one to two days of tooling (a shop-decision recorder with C as the
labeller, a shop-phase BC path in `train_bc.py`, registration). The advisor's list of what the pre-registration must
decide is at the end of its section 3.

Steps for the new thread, in order:
1. Pick up (protocol step 1); start a new log `notes/decisions/shop01_campaign.tsv`. Confirm the upgrade thread has
   released the box.
2. Gather the facts (owner's global instruction): the advisor note; entries 27 (run08), 36; `scripts/shop_in_loop.py`,
   `scripts/scripted_shop.py` (arm C), `scripts/train_bc.py`; which actions are shop-phase; the action-table layout in
   the shop phase. Measure label-collection speed with a small smoke first.
3. Draft `notes/decisions/shop01_preregistration_DRAFT.md`; a FRESH Fable advisor reviews it (not the one that proposed
   shop01); revise; freeze (sha256 + commit in a log row).
4. Tooling test-first; arm the heartbeat; then seed 1. Make each stop gate enforce itself (ft01 trail review, flag 5):
   a gate unit that reads the gate's number and stops the training units when it fires, instead of waiting for an
   agent to read it (ft01's gate (b) panel ran unattended, but a firing gate would have sat unread while training
   went on to 1M; gate (a) was unwatched from 242k to 500k).

Small readouts also queued (advisor section 5, about 10 CPU-minutes each, wording of entry 36 only): batch-2 agreement
with the teacher of run10_s1 and run07_s1: `agreement_readout.py --run runs/gapw01_s1 --model runs/run10_s1/final.zip
--eval-data runs/teacher01_data2` (the `--run` folder only supplies the trained-on games for the refusal check; batch 2
was never trained on). If a from-scratch agent also agrees about 0.35, entry 36's "none of the prior is left to see"
reading holds; add the result to entry 36 as a dated note.

No 2M extension of ft01 and no further ft01 panels (advisor: the 500k-to-1M slope is -0.11 +/- 0.26).

**shop01 launched 1 Nov 2026** (owner's go). Earlier note: the box belonged to the upgrade
thread, and the owner decides when the next campaign starts. Launch it with `t3_thread_launch`, workspace root, title
shop01, message "Follow notes/campaign_protocol.md; start at notes/decisions/handoff.md." once the box is released.

## What is running
Nothing of ft01. All ft01 units stopped at 20:00 SGT 31 Oct (log row "stop"). Unit `balatro-site` keeps serving `site/`.

## What finished (ft01; all in the log and data/)
- Verdict IMPROVES (frozen rule, marginal): ft01_sK@1M + C minus gapw01_sK + C +0.09 / +0.49 / +0.80, copies-mean
  +0.46 +/- 0.36 (CI +0.10 to +0.82). Under run08's per-seed rule, which `scripted_shop._verdict` prints, the reading
  is no measured difference. Minus run07 + C -0.24 +/- 0.32 (no seed past the bar); minus the lookahead + C -1.89 +/- 0.46.
- @500k: +0.57 +/- 0.37 over the clone; @1M minus @500k -0.11 +/- 0.26 (the gain came early, then flat).
- Win rate 4 / 2 / 4 of 300 (about 1%), like every hand-play route with shop C.
- Batch-2 exact agreement with the teacher 0.50 -> 0.35 (prediction missed); five-card discards 66 / 71 / 65% -> 41 /
  15 / 34%; seed-1 failure analysis: 72 deaths holding a discard the lookahead clears (clone 70), weak-board deaths 86.
- Tooling: ft01 registration (scripted_shop CHECKPOINTS 500k / 1M, reevaluate rows @500k / @1M / @2M),
  `agreement_readout.py --model`, `scripts/ft01_lanes.sh` (resumes only from 50k checkpoints), tests
  `tests/test_ft01_tooling.py` (3); protocol heartbeat rule with `tests/test_campaign_protocol.py`.

## Open decisions waiting on the owner
- None from ft01. The shop01 plan will need its own pre-registration; under the standing instruction a fresh advisor
  freezes it.

## Standing owner instructions
- "Whenever in doubt, always ask the advisor and finish this project autonomously" (28 Oct). Decisions that would
  have gone to the owner go to a Fable advisor; check its claims against the data; log the decision before it takes
  effect; report to the owner afterwards with an "Attention" section.
- **Freezing** (owner, 29 Oct, answering the open question of the gapw01 handoff): the standing instruction covers
  freezing pre-registrations and amendments, provided a FRESH Fable advisor does it, one that did not propose the plan.
- An advisor round with a Claude Fable sub-agent after every finished training run and evaluation; a fresh advisor
  for choosing the next experiment.
- **Aim** (owner, 31 Oct; AGENTS.md 5c974d2): an agent that WINS Red Deck at White Stake (24 blinds). The headline
  number is the panel win rate; blinds beaten stays the progress measure. Each hypothesis states how it moves the
  win rate.
- **Next deck** (owner, 31 Oct; AGENTS.md fd1de7b): Blue Deck, White Stake, once Red Deck wins at least 50% of the
  300-seed panel's games in two evaluations in a row (no loopholes; recipes judged across seeds). Tell the owner
  before training on it. `scripts/balatro_wrappers.py` hard-codes `back_keys=["b_red"]`.
- **Heartbeat** (owner, 31 Oct): every campaign thread arms a scheduled-task heartbeat at launch and deletes it at
  close-out (`notes/campaign_protocol.md` step 3 and 7).
- **Box**: released by the jackdaw upgrade thread on 1 Nov 2026 (SGT).
- Times to the owner in SGT. Replies that need a decision open with "Decision needed".
- Push to GitHub only when asked (last push 27 Oct; everything since is local).
- Rebuild the results page with `scripts/build_results_page.py`; give the owner the tailnet URLs
  (http://lostcase.taile462c1.ts.net:8080/).

## Unusual on the box
- A reboot kills every job. Keep total workers at 6.
- `scripted_shop.py --record` and `reevaluate.py` both rewrite `data/jackdaw_<installed commit>/*.csv` (now
  `data/jackdaw_42404f6/`): never run two at once.
- `tail -2` fails on this box (use `tail -n 2`).
- Training processes end with a harmless `FileNotFoundError` traceback from multiprocessing's exit cleanup
  (`/tmp/pymp-*`) after `done:`; the model is saved before it.
- `scripted_shop.py`'s printed verdict uses run08's per-seed rule; apply the frozen rule of the experiment yourself
  (`logs/ft01_primary.py` is a pattern).
- An agent-side wait stops at 2 hours and the harness says not to restart a wait that had the longest timeout: the
  heartbeat is what wakes the thread.

## Open items from the jackdaw upgrade (not blocking shop01)
- Lookahead + C and greedy + C panels on 42404f6 (about 6 h).
- An upstream note on 42404f6's Cerulean Bell action-table filter (it shifts action indices; we restore the full table,
  `install_full_card_table` in `scripts/balatro_wrappers.py`).
- Rust jackdaw (owner, 1 Nov 2026): investigate later, after shop01, if training speed is the bottleneck; file
  upstream suggestions (a hand setter, RNG control for previews and clones) from that investigation then, not now.
  Measurements: `notes/decisions/rust_speed_measurement.md`; port verdict (no-go now):
  `notes/decisions/advisor/rust_port_decision.md`.
