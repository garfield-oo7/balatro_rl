# Round 34: facts and pre-registration draft (brief for one Opus seat)

Written 27 Nov 2026 by the Round 34 thread. Repository root: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f`
(branch `round34`). You gather the facts, then draft the pre-registration. A Sol + Opus plan council reviews the draft
afterwards; you do not freeze anything.

## What was decided

Read `notes/decisions/rust_port/round34/lever_decision.md` first (the council's agreed text), then the two round 2
seat notes `advisor/round34_lever_{sol,opus}_r2.md` (Sol's and Opus's first-step designs, kills, costs and verdict
preferences). The lever: deploy the three Stage C P slot-1 copies (`shop26c2p1_s{1,2,3}+ov2`) in the unchanged
LHF2RR78AOa4 stack against the shop13c parents. No training.

## Part 1: facts (write `notes/decisions/rust_port/round34/facts/prereg_facts.md`)

Each fact with its file and line, marked [read] or [run] (you ran a read-only check). Cover:
1. **Route admission.** How LHF2RR78AOa4 is admitted today (`scripts/rust_scripted_shop.py` Round 29 block near line
   429, `scripts/rust_shop_panel.py` near line 951, the Round 30/31 guards). What a new named Round 34 route needs:
   arms, deal lists, model pins (sha256 of the six `final.zip`; find where each model lives on Linux and on the Mac,
   e.g. `archive/jru/shop20_work/run/runs/.../shop13c_s*/final.zip` and the Stage C P finals), code pins, host id.
   Which tests scan route constants (`tests/test_ao_rule.py`).
2. **The archived control.** `data/round29_lhf_980000/` (README, `pairs.csv`): which columns are the LHF2RR78AOa4
   outcomes (`world_*`), how the zero-fill rows are encoded, what per-game evidence exists beyond the final outcome
   (blinds, win, steps, streams), and therefore what a parent replay in the smoke can be compared on. Was Round 29's
   control played at the same engine build and code that a Round 34 run would use? If code has moved since, say which
   files and whether play could differ.
3. **The pilot deal list.** Reproduce the 300 deals: ascending SHA-256 of `round34-fixed-p1-v1:<deal>` over
   980000-980999; give the list's sha256 and the parents' wins (Sol: 31), games beating 9 blinds (793), reaching the
   final boss (98).
4. **The panel rows.** Which stored `shop13c_s*+ov2+shopLHF2RR78AOa4` panel rows exist (`data/jackdaw_0.2.3/per_seed.csv`)
   and at which build.
5. **Deal ledger.** Recheck against `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` and
   `round33/facts/step1_facts.md` section 4 that 927000-928499 is unspent and unreserved, and list what else is
   reserved.
6. **Cost, from measured runs only** (owner direction): Round 29 panel (900 games on the Mac at W=12, about 2.5 h),
   Round 32 Phase 1 (1,655 games, 5.09 active Mac h, 437 MB), Round 29 Stage B. Per-game worker seconds for this stack
   on the Mac, and on Linux as fallback. Disk per game. Use `scripts/machine.py` output for the Mac's workers only as
   reported in recent log rows (no Mac access).
7. **Existing tooling** to reuse: the panel runner, checkpoint/resume, `finalize_panel.py`, `ao_check.py`, the Round 29
   zero-fill and pair-export code, the Round 33 run driver and watchdog (`scripts/round33_*.py`). Say what can be reused
   unchanged and what is new code. Keep new code small.
8. **Minimum tests** (`notes/minimum_tests.md`) that apply.

## Part 2: draft (write `notes/decisions/rust_port/round34/prereg.md`, marked DRAFT v1)

Follow the structure of `round33/step1_prereg.md` and `notes/campaign_protocol.md` step 2: question, hypothesis, recipe
(one change from a named baseline: the network), arms, deals, smoke, pilot, kill, fresh verdict and its rule,
secondary readouts (by lineage; wins gained and lost; blinds; where games end), stop rules, monitoring, expected cost
(measured), expected disk use, review plan (lever_decision S5), routing table for every outcome, hard constraints
(AO kept; never a reward term; no file removal without the owner).

Two choices are open; write each as an explicit option with the evidence, and give your recommendation:
- **Pilot kill:** Sol's "under 8 net wins" vs Opus's "paired blinds >= +0.10 and net wins >= 0" vs Sol's gate plus
  "paired blinds >= 0" (Opus r2 section 3.2 table).
- **Fresh verdict primary:** wins (Sol) vs blinds with win point estimate >= 0 (Opus; Rounds 27 and 29 precedent).
  Remember the project's headline is the panel win rate.

Keep it short and buildable: the process note rules (`round32/closeout/process_note.md`) apply; do not design for
cases that cannot occur. Feasibility first: state the pilot's pass probabilities at zero and at a plausible lift.

## Limits

Read-only for code: no code edits, no games, no training, no Mac access. Small diagnostics on existing records are
fine (at most 2 cores, with nice). Write only the two files above. Do not commit. Plain language; the owner is
learning RL. When done, reply with the two paths and the two open choices with your recommendation.
