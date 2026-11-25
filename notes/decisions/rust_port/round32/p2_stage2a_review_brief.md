# Code review brief r1: Round 32 Phase 2 build stage 2a (fresh Sol)

**Goal.** Phase 2 estimates, for 8 frozen late-window shop rules (K1, K2, K4, K5, K7, K9, K11, K12), the paired change
in reach-and-clear probability of later blinds. Each comparison is between the rule acting at its first qualifying
state and the baseline's recorded decision, both played from shop states rebuilt from public data. Stage 2a builds
everything that produces a score:
- the two arms and their continuation (P32, S32, the horizon, targets);
- the eight rules' treatment sequences;
- the dispatcher, with worker isolation, caps, resume, the timing batch and the D rule.

Your verdict decides whether this head is fit to run the timing batch, then the scoring runs, on Phase 1 states.

**Stage 1 is closed.** The replay gate PASSED on its one binding attempt (`round32/facts/phase2_gate/`, campaign-log
verdict row 25 Nov 2026). Plan 6.2's main branch holds, so the control replays RR78 through the bare adapter, and the
"control lacks RR78" branch is never taken in production. Stage 1 code (`round32_p2_map`, `round32_p2_check`,
`round32_rr_bare`, `round32_replay_gate`) is out of scope except where 2a calls it.

**Code.**
- Location: worktree `/home/lostcase/.t3/worktrees/balatro_rl/round32`, branch `round32`, head `1a944552b`.
- Modules under review: `scripts/round32_p2_policy.py`, `scripts/round32_p2_arms.py`,
  `scripts/round32_p2_dispatch.py`.
- Tests: `tests/test_round32_p2_stage2a.py` has 40 tests. A separate child wrote them first, aligned them to A6 at
  `dc8f275d2`, and the builder could not edit them.
- Build report: `notes/decisions/rust_port/round32/p2_stage2a_build_report.md`, with 19 judgment calls, the cost per
  unit, the output size and the not-wired items.
- Coordinator rulings on test readings: the campaign-log row of 2026-11-25T05:18:09Z,
  `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

**Spec, in precedence:** `round32/amendment_A6.md` v3 FROZEN, `amendment_A5.md` v3, `amendment_A4.md` v3,
`amendment_A3.md` v3, A2 v4, A1 v2, plan v4 (`notes/decisions/rust_port/round32_plan.md`) sections 2, 4 (rules and
shared terms), 6.2-6.6, 9, 10. Roster and full-cap allocation: `round32/phase2_roster.md`. Brief:
`round32/p2_stage2a_brief.md`. Stage 1 review r2 (the M2 join ruling):
`notes/decisions/advisor/round32_p2s1_code_review_sol_r2.md`.

**Questions.**
1. **Does each module do what the frozen texts require?** Look for properties, not examples:
   - the arms differing by anything other than the rule's action;
   - a hidden value reaching a worker or a P32 decision;
   - a treatment sequence that departs from plan 4.3 or A6;
   - a target credited to the wrong cell, or a relabel not caught;
   - an unsupported condition that still produces a score;
   - RR78 run outside the qualifying visit, or more than once per arm;
   - a refusal path that skips A4 item 1 or A6 item 19;
   - a cap or 1.5x stop that can be overrun;
   - a resume that reuses a unit under a changed binding;
   - `choose_D` departing from plan 6.6 and A6 items 2-4, 17 and 18;
   - nondeterminism across processes.
2. **Rule on each of the 19 judgment calls in the build report:** ACCEPT, or CHANGE with the required behaviour. Give
   explicit rulings on these:
   - **Call 1.** Both arms always play to their own stop. A6 item 7 says "stop the pair", and the Q1 test compares
     the null rule's two traces even on unsupported pairs.
   - **Call 2.** Private history fires after any step that leaves Fortune Teller or Satellite on the board.
   - **Call 4.** The shrink calls `allocate(frames, c, c)`, not `alloc.shrink`, under A6 item 3.
   - **Call 5.** The dispatcher has its own lighter join, with no blob re-hash and no `r_pairs` checks. Does it meet
     the M2 ruling, "Stage 2 must require that join for every in-scope kind (a) exit before dispatch"?
   - **Call 7.** The resume binding covers the static import closure of 72 files.
3. **Output size.** One D = 32 unit writes 0.69 MB, about 0.83 GB raw for 1,200 units and 3.3 GB at D = 128, against
   the plan's disk estimate (section 9).
   - Which trace detail must be stored for stage 2b (plan 6.5, 7, 8; A4 item 10) and for audit?
   - May unit files be gzipped, or traces kept for a fixed hash-chosen sample of draws, without any spec change?
4. **Not wired.**
   - Nothing writes `UNITS.json` from Phase 1 documents (`build_units` takes two loader callables), and nothing
     writes `DLOG.json` from the receipt and ledger.
   - Are the interfaces those writers must fill complete and unambiguous?
   - Name the properties the writers must meet, as probes the coordinator can turn into tests: each work unit built
     from the frozen allocation at the full cap; `prepare` run on every anchor before the timing list (A6 item 18);
     the M2 join; the descriptor allowlist.
5. **Anything that needs an interpretation the frozen texts do not settle:** name it as AMENDMENT NEEDED. Do not
   resolve it in code.

**Verdict, per stage:** (a) arms and policy; (b) dispatcher, timing and D. Each is PASS or FIX. For every FIX item,
give:
- the property it breaks;
- a probe that fails on the current code: a script you write under
  `notes/decisions/rust_port/round32/facts/p2s2a_cr_sol1/`;
- the required behaviour.

End with one line per stage.

**Pre-declared route** (process note `round32/process_note_review_rounds.md`): at most 3 review rounds.
- After a FIX, a tests-only child turns your probes into tests, red first. Then a fix child makes them green without
  editing them.
- After round 3, the coordinator applies only fixes whose acceptance is a named probe. Anything needing judgment goes
  to the Sol + Opus council as an amendment.
- If both stages PASS, the coordinator writes the stage 2a freeze row, wires the UNITS and DLOG writers against your
  question 4 properties, and runs the timing batch.

**Limits.**
- Read-only except your output file and your probe folder. No commits.
- Linux only, at most 2 cores. Do not use `/tmp`: it is a quota-limited tmpfs. Use `--basetemp` under your probe
  folder.
- Firewall:
  - no arm, rebuild, checker or dispatcher run on any Phase 1 production state, saved smoke state or fixture;
  - do not open `runs/round32_phase1/phase1_mac` or `runs/round32_phase2/`.
  - Round 24 development states and synthetic states are allowed.
- No Phase 2 score or rule effect.
- Python: `~/.cache/jdvenvs/py-rust023/bin/python`.

**Output:** `notes/decisions/advisor/round32_p2s2a_code_review_sol_r1.md`.
