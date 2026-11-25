# Code review brief r3 (the last): Round 32 Phase 2 stage 1, the replay gate only

Same goal, spec, verdict format and limits as rounds 1 and 2 (`round32/p2_stage1_review_brief.md`,
`p2_stage1_review_brief_r2.md`). Map, checker, adapter and AO passed review r2 and are out of scope unless a gate fix
changed them (it did not: only `scripts/round32_replay_gate.py` changed after `17178e0a1`).

Review `scripts/round32_replay_gate.py` at commit `f5b764cd6`. Round 2: `notes/decisions/advisor/round32_p2s1_code_review_sol_r2.md`
(gate FIX: G1-G4, G5, G6a-c) and probes `facts/p2s1_cr_sol2/`; tests encoding it: `tests/test_round32_p2_stage1_r2.py`
(red at `284fa5fbd`, now 11/11 green); r2 and r1 probes rerun unchanged: 9/9 and 13/13 green. Fixes and 10 new
judgment calls: section "r2 fixes" of `round32/p2_stage1_build_report.md`; claim evidence
`facts/phase2/r2_claim_copy.py` (`.out`). Coordinator ruling applied: the one-run claim is keyed on content (gate head,
map sha256, pinned list digest, verified input-snapshot digest), stored under `<git common dir>/round32-gate-claims/`.

**Rule on:** each r2 item closed as a property (try new members); the 10 new calls (ACCEPT or CHANGE), especially
call 1 (empty-OUT snapshot by path), call 2 (test runs leave claim folders beside the production claim; reruns after
a reboot can collide), call 4 (one named machine), call 7 (members kept under a population gap); and whether the gate
is ready to freeze and run once on the Linux box.

**Pre-declared route (last round):** if FIX, the coordinator applies only fixes whose acceptance is a named probe you
supply (the probe becomes a test); anything needing judgment goes to the Sol + Opus council as an amendment. Write
your verdict to `notes/decisions/advisor/round32_p2s1_code_review_sol_r3.md`, probes under
`notes/decisions/rust_port/round32/facts/p2s1_cr_sol3/`. Your claim tests may write under the git common dir's
`round32-gate-claims/`; use distinct temporary paths. One verdict line for the gate.
