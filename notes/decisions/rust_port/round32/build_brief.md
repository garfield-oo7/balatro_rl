# Round 32 Phase 1 build brief (the shop-records facts pass)

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
Work in pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md
(read the Claude Code adapter `docs/harness/claude-code.md` in the same plugin first).

**Goal.** Build the code the frozen Round 32 plan needs before any Phase 1 game is played: the Round 32 admission and
route, the capture (records, decision-state artifact with its lossless public/hidden split, RR78 firing records,
private replay fixtures, offer fates), the dispatcher and launchers with the caps, the identity checker (archive
replay, on/off, coverage), and the rule module (K1-K13 triggers and choices, the qualifying walk, unknowns, Phase 1
counts and gates), each with tests. No production game, identity batch or Mac job happens in the build; the
coordinating thread runs those after a fresh Sol code review. **Phase 2 code (section 6 mechanics) is out of scope.**

## Read first, in this order
1. `notes/decisions/rust_port/round32_plan.md` (v4, FROZEN, sha256 3945a7c15515f20f6c98fb8e87c78b7fccbad6834d471a17b000b58db22bb84e).
   Sections 2 (definitions), 3 (capture), 4 (rules and the walk), 5 (identity), 7 (gates), 9 (caps, launchers, disk),
   10 (stops) and 11 (the build list) are your specification. Section 6 shapes what Phase 1 must record (decision
   points, recorded first decisions, RR78 firing records, fixtures); do not build its mechanics.
2. `notes/decisions/rust_port/round32/lever_decision.md` (binds where the plan is silent).
3. `notes/decisions/rust_port/round32/facts/phase0_code.md`: hook points with line numbers (C1), engine reads and the
   reads that must never be called (C2), the mask classes (C3), admission (C4), identity tooling to reuse (C5), sizes
   (C7a), the build outline and its ten risks (C8). `phase0_data.md` for the archive loaders and keying.
4. Lists: `round32/lists/sample.tsv` (42037e3a...), `identity30.tsv` (ae6d7371...), `rr78_replay20.tsv` (a4e2feee...),
   and their generators `round32/facts/phase0_joins.py`, `rr78_replay_list.py`.
5. Precedent: Round 31's build (`scripts/round31_dispatch.py`, `scripts/round31_check.py`, `scripts/round31_lists.py`,
   the `ROUND31_*` admission and trace switch in `scripts/rust_scripted_shop.py` / `scripts/rust_shop_panel.py`,
   `tests/test_round31*.py`, `notes/decisions/rust_port/round31/build_report.md`).
6. `AGENTS.md` (joker reorder never drops; `tests/test_ao_rule.py`), `notes/minimum_tests.md`.

## Deliverables (plan section 11)
1. **Admission and route.** Round 32 admits exactly the copy-deals of `sample.tsv` (the identity list is a subset) on
   arm LHF2RR78AOa4 only, binding the list files by sha256; refuses any other copy-deal, arm, or the reserved ranges
   (981000-982499, 983000-985999, 953000-955999); bypasses `check_round29_deal` in the Round 31 pattern. Trace, event
   steps and hand-event steps on. A post-reset hash. The new route constant goes into `tests/test_ao_rule.py`'s scanned
   routes.
2. **Capture** (`scripts/round32_capture.py` plus a `capture=None` parameter at the C1 hook points): plan 3.2 items 1-6
   and 3.3, with these hard requirements:
   - capture off must leave the route byte-identical to the baseline route (the on/off check, plan 5(b));
   - reads only from the loop's existing table and masks and the `&self` reads in C2; never `action_table`,
     `observation`, `Game.check`, `preview_play`; `isolation_state` unchanged around every capture call;
   - every RR78 post-reroll shelf (C1: `rr_step` and after `fire_rr`), the proposed exit and the post-scripted exit;
     pack contents and the dealt hand; tag packs keyed by step;
   - R pair rows scalar only (no `post`, no arrays); RR78 firing key, and reroll count and next decision at each R
     evaluation k;
   - the artifact: public part = an allowlisted schema (section 2), hidden part = every other snapshot field; within-game
     content dedup; each decision row carries its public-part hash; the **pre-action boundary hash** rule of 3.2 item 4
     (reassembled state's hash = post-action hash of trace step s - 1, or the post-reset hash at s = 0);
   - private replay fixtures for the 20 anchors of `rr78_replay20.tsv` (lossless pre-firing snapshot, original deal and
     visit, pre-step hash, resolved helper trace), stored apart from the artifact;
   - offer fates joined by `sort_id`, reroll and exit fates distinct.
3. **Panel and dispatcher** (`scripts/rust_shop_panel.py` route records and side files; `scripts/round32_dispatch.py`):
   games in `sample.tsv` run order; per-game archive-replay gate (quarantine until it passes; a mismatch stops the
   pass); resume refuses a different capture flag, model, list or head; per-host active time logged (retries included);
   a hard deadline and a 1.5 x revised-forecast limit that stop dispatch and terminate in-flight work; the 1 GB output
   cap per machine; Linux as systemd user units; the Mac as the detached launcher with an exit marker and power-pause
   accounting (Round 31's pattern); the identity on/off batch mode over `identity30.tsv`. Prefix acceptance per 3.1
   (census first).
4. **Checker** (`scripts/round32_check.py`): (a) archive replay against the Round 29 world for both source types,
   reusing `round31_check`'s comparator; (b) the on/off comparator with a frozen field allowlist; (c) every coverage
   check in plan 5(c), including the lossless split at the boundary hash and the fixtures' hashes against the trace.
5. **Rules** (`scripts/round32_rules.py`): section 4's triggers and choices as pure functions of the public state (T*,
   preferred rank and suit, fits T*, U_T with the fixture-verified targeted-tuple resolver, L_T, L_S, L_V); the
   qualifying walk (4.1) including unknowns and certain/possible bounds; the K13 retrospective free-slot-visit label;
   Phase 1 counts per rule and window, E_max within horizon (provisional) and over all later cells, recurrence, the
   early rows, the W_1 roster test (6.5), and the descriptive readouts of 3.4. Use `phase0_data.md` D2's conversion
   table (recompute it from the archive in code, do not hard-code it).
6. **Tests** (`tests/test_round32.py`; failing first where they test new behaviour): admission; read neutrality;
   on/off identity on one fixture game with an RR78 reroll and an AO swap; coverage incl. the lossless split and
   fixtures; the mask classes on a fixture shop (incl. the targeted-Tarot shop-phase absence); each resolver and
   trigger on hand-made states; the walk's unknown handling; `tests/test_ao_rule.py`. Run `notes/minimum_tests.md`
   item 1 on Linux.
7. **A short Linux smoke** of the capture on 2-3 games from `identity30.tsv` (capture on and off) is allowed, to
   measure bytes per game and capture overhead for the reprice; report the numbers. No other game.
8. **Build report** `notes/decisions/rust_port/round32/build_report.md`: what was built, test results with evidence,
   the smoke numbers, every deviation or open point numbered, branch and head SHA.

## Rules
- Do not edit the pinned files: `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_score.py`, `public_view.py` and the
  other `V2_SOURCES`, `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py`, `crash_capture.py`, `native/`
  (`tests/test_round30.py:147-156`). No rule-module change (`replacement_rule.py`, `joker_order_rule.py`): read R's
  pairs from `q_fired` after `fire_rr` returns.
- Deals: only 980000-980999 copy-deals in the frozen lists. No Mac access, no training, no other games.
- Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. Tests and the smoke with at most 4 cores,
  `nice -n 10`. Models: copy the three shop13c `final.zip` (and `manifest.json`) into your worktree's
  `runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` from
  `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/` and check sha256 against
  `scripts/shop20_check.py:80-82` (never commit them; `runs/` is git-ignored). Archive at
  `/home/lostcase/personal_projects/balatro_rl/archive/round29/out` (read-only).
- If a plan rule cannot be built as written, stop that item, write the conflict in the build report with evidence,
  and continue with the rest. Do not reinterpret the frozen plan.
- Commit on your branch in small verified units; push the branch. Do not merge into `round32` or `main`. Remove
  nothing outside your worktree.
- Your final message: branch, head SHA, the test results, the smoke numbers, and the numbered open points.
