# Council review, Stage 1 round 1: env layer of the jackdaw Rust port (balatro_rl)

You are one of two independent reviewers (the other is a different model, in parallel, same brief). Stage 1 passes only
when both say AGREE with no open objection. Every objection cites file:line, an output file, or a command you ran. Up to
three rounds; what is still disputed after round 3 goes to the owner.

## Context

balatro_rl trains a MaskablePPO agent to win Balatro (Red Deck, White Stake) in the `jackdaw` simulator, and is porting from
jackdaw 42404f6 (Python engine) to Rust jackdaw 0.2.3 **one to one**: the only allowed differences are named Rust
game-rule fixes (each with source line and a reproducer) and Aura's choosable target; an unexplained mismatch blocks the
gate. The plan is frozen (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, sha256 3ea36fa8...1d1be); Stage 0 passed
(`notes/decisions/rust_port/stage0.md`, header, obligations, owner decisions 1-4). **Stage 1** is the plan's stage table
row 1 (plan:158) with sections 4 and 5: the env layer (`balatro_wrappers.py`, `evaluate.py`, `sim_smoke.py`: adapter,
`CompatGymEnv`, per-step state cache, `_MASK_TABLE`, `game_state().won`, versioned run paths) and the tests the row lists.

## Read (repo root `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`, branch `jackdaw-rust-upgrade`)

- **The stage report:** `notes/decisions/rust_port/stage1.md` (decisions 1-7 taken before the build; what was built; results
  against each plan-row test; divergence classes; rule-fix candidates up for admission; open items).
- Supporting: `stage1/facts.md`, `stage1/plan_draft.md`, `stage1/obsdiff/report.md`, `stage1/testdata/report.md`,
  `stage1/classify/report.md` (+ `out/summary.md`, `out/p1_rows.md`), `stage1/build/notes_23.md`, `notes_456.md`,
  `notes_7.md` (+ `out_7/`), `stage1/speed/report.md`.
- Code: `scripts/compat_env.py`, `scripts/balatro_wrappers.py`, `scripts/obs_compat.py`, `scripts/evaluate.py`,
  `scripts/sim_smoke.py`, `scripts/train_ppo_baseline.py:320-330`; tests `tests/test_rs_*.py`.
- Decision log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (rows from "Stage 1 pre-build decisions" on).
- Python side: frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port` (`py-42404f6`); Rust side `py-rust023`. Test data
  in `/tmp/jru/stage1_testdata/` (manifests in the repo). Upstream source read-only: `git -C ~/personal_projects/jackdaw-balatro
  show v0.2.3:<path>`. Lua 1.0.1o source, if you need it: `/tmp/balatro_src_1.0.1o/`.
- Run the suite yourself if you like: `cd <repo> && OMP_NUM_THREADS=1 JRU_P1_STRICT=1 taskset -c <your core>
  ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q tests/test_rs_*.py tests/test_fast_enumeration.py` (about 2.5 min).

## Questions

1. **Gate.** Does Stage 1 meet its row: is every listed test present and passing, or deferred by a recorded decision you
   accept? Name anything missing or weaker than the row asks.
2. **Coordinator decisions to confirm** (taken without the council; the gate confirms them): decisions 1-7 in
   `stage1.md`; decision 2's measured outcome (build the base-obs layer now); G12-obs passed through rather than copying
   42404f6's stale-blind disable; the deeper-policy third tape set; R1-R7. Confirm or object, per item.
3. **Admission list.** Are the rule-fix candidates correctly evidenced for admission at this gate? Two are weak and must be
   ruled explicitly: (a) **G12-obs** has no transferred-state reproducer (native evidence only; the pinned converter lacks
   classes B and C); (b) **G182** is still "unconfirmed against vanilla" (Rust's `pairs` order from a probe), and tapes3 now
   shows 6 real $4 To Do List payout differences. Admit now, or hold as candidates until Stage 2 (converter B/C) / Stage 3?
4. **G13 on 710074** (tapes3, The Magician under The Pillar) is the first rule fix T saw change a game result: per
   `build/notes_7.md:120` the score is 2,538 vs 2,808 and only Rust beats the Ante 4 boss. Does the classification as a
   named rule fix (Rust `pools.rs:345-351`, 42404f6 `game.py:2585-2588`, Lua `card.lua:275, 365`) stand? Check the claim.
5. **T harness hole** (`stage1.md` open item 2): the strict replay flags an event only when the state matched just before,
   so a new class starting while an earlier divergence is open is not caught. A cheap close exists: fold `classify/scan.py`'s
   continue-after-divergence matched diff into the strict test so every onset is labelled. Must this close at Stage 1, or
   is it a Stage 3 obligation?
6. **Soundness.** Are `CompatGymEnv`'s edits (a)-(e), the `StateCache`/one-hand-read rule (and its Aura-in-pack exception),
   the base-obs layer (last-round record, D and A rules, [21] rule via `Game.to_dict()` once per round) and the test-only
   `install_game` helper faithful to plan sections 3-5 and 42404f6, with nothing approximate?
7. **Verdict:** AGREE / AGREE WITH CHANGES (exact changes) / OBJECT (blocking). Separate blocking items from refinements
   later stages can settle.

## Disclosures

- Helper reports were saved by the coordinator where the helper harness refused writes; several are condensed (every
  number and line kept). The 710074 score pair is stated in `build/notes_7.md` (not in a stored output file); the G13
  debuff difference itself is in `build/out_7/repro_7.txt`.
- Commit 99b449a swept a partial `balatro_wrappers.py` without its new modules (HEAD would not import); fixed in b8a7ede.
- Core use overshoots: two overlaps of about 80 s on 2 cores, short utility runs without `taskset`.
- T reaches Ante 6 at most; Ante 8 only by hand-built fixtures (Stage 3's T is the deep test).

## Limits

Read-only: do not edit any repo file except your output file; no commits. At most 1 core (`taskset -c 6` Sol, `taskset -c
7` Opus); check `uptime` first. Never game seeds 100000-100299 or 200000-200029. No training, panels, `reevaluate.py`,
`scripted_shop.py --record`, nothing under `data/`; nothing upstream; no Fable sub-agents.

## Output

Write your review to OUTPUT_PATH (Verdict; Objections numbered, BLOCKING or REFINEMENT, evidence, exact change; Answers to
questions 1-6; What you verified). Reply with the verdict and objections in under 40 lines. If your harness refuses the
write, put the full review in your final reply.
