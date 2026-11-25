# Code review brief r1: Round 32 Phase 2 build stage 1 (fresh Sol)

**Goal.** Phase 2 scores 8 frozen shop rules from shop states rebuilt from public data. Stage 1 is the
reconstruction map, the scorability checker, the bare-Game RR78 adapter with AO v1, and the replay-gate script. The
gate (20 recorded firings, Check 1 and Check 2, plus A5's fresh set) is the plan's single point of failure and runs
once, at the reviewed head, after a freeze row. Your verdict decides whether that head is fit to freeze.

**Code** (worktree `/home/lostcase/.t3/worktrees/balatro_rl/round32`, branch `round32`, head `efc5b695d`):
`scripts/round32_p2_map.py`, `scripts/round32_p2_check.py`, `scripts/round32_rr_bare.py`,
`scripts/round32_replay_gate.py`, `notes/decisions/rust_port/round32/phase2_map.md`, tests
`tests/test_round32_p2_stage1.py` (written first by a separate child; the builder could not edit it) and
`tests/test_round32_p2_map_vectors.py`. Build report with 25 judgment calls:
`notes/decisions/rust_port/round32/p2_stage1_build_report.md`. Probes: `facts/phase2/stage1_*`.

**Spec, in precedence:** `round32/amendment_A5.md` v3 FROZEN (with its Freeze section), `amendment_A3.md` v3 FROZEN,
`amendment_A4.md` v3 FROZEN (items 6, 9), A2 v4, A1 v2, plan v4 (`notes/decisions/rust_port/round32_plan.md`)
sections 2, 3.2, 6.1, 6.2. Brief: `round32/p2_stage1_brief.md`. Facts: `round32/facts/phase2_build_facts.md`.

**Questions.**
1. Does each module do what the frozen texts require? Look for properties, not examples: a hidden value that can
   reach the rebuild or the worker; a public field the rebuild drops or alters; a refusal that can be bypassed; a
   Check 2 comparison that can pass with a partial, stale or mismatched record; a gate path that can pass without all
   49 evaluations, every fresh member and Check 1; a scoring path that can enter Check 2 mode; nondeterminism.
2. Rule on each of the 25 judgment calls in the build report: ACCEPT, or CHANGE with the required behaviour.
   Call 21 (the fresh set reads every file under `capture/records/` as an accepted game) needs an explicit ruling.
3. Is the map (`phase2_map.md`) complete and faithful to A3 items 1, 4, 5, 6 and A4 item 6? Is the exact list right?
4. Anything that needs an interpretation the frozen texts do not settle: name it as AMENDMENT NEEDED, do not resolve
   it in code.

**Verdict, per stage:** map and checker; adapter and AO; gate script. Each PASS or FIX. For every FIX item: the
property it breaks, a probe (a script you write under `notes/decisions/rust_port/round32/facts/p2s1_cr_sol1/` that
fails on the current code), and the required behaviour. End with one line per stage.

**Pre-declared route** (process note `round32/process_note_review_rounds.md`): at most 3 review rounds. After a FIX, a
tests-only child turns your probes into tests (red), then a fix child makes them green without editing them. After
round 3, the coordinator applies only fixes whose acceptance is a named probe; anything needing judgment goes to the
Sol + Opus council as an amendment.

**Limits.** Read-only except your output file and your probe folder. No commits. Linux, at most 2 cores. Firewall
(A3 item 1): no rebuild, checker or Check 2 run on any Phase 1 production state, saved smoke state or fixture; do not
open `runs/round32_phase1/phase1_mac`; do not run the gate on real data. Round 24 development states and synthetic
states are allowed; full-fixture adapter runs on the saved fix C smoke (never through the map) are allowed. No Phase 2
score or rule effect. Python: `~/.cache/jdvenvs/py-rust023/bin/python`.

**Output:** `notes/decisions/advisor/round32_p2s1_code_review_sol_r1.md`.
