# Code review brief r2: Round 32 Phase 2 build stage 1 (fresh Sol)

Same goal, spec, questions, verdict format, pre-declared route and limits as round 1
(`round32/p2_stage1_review_brief.md`). Review the code at commit `17178e0a1` (branch `round32`).

**Round 1:** `notes/decisions/advisor/round32_p2s1_code_review_sol_r1.md` (FIX on all three stages: M1, M2, R1-R3,
G1-G6) and its probes `facts/p2s1_cr_sol1/probe.py`. A tests-only child encoded each item as a family
(`tests/test_round32_p2_stage1_r1.py`, red at `34d64f7ea`); a fix child made them green without editing them; the
r1 probes rerun unchanged give 13 of 13 green. Fix details and 14 new judgment calls: section "r1 fixes" of
`round32/p2_stage1_build_report.md`.

**Rule on, in addition to round 1's questions:**
1. Whether each r1 item is closed as a property (try new members of each family, not only r1's cases).
2. The coordinator's M2 ruling: the requirement that an in-scope kind (a) exit carry validated RR78 facts is enforced
   at the firing-key join (the replay checker now, the stage 2 dispatcher later), not in `scorable`, because the
   frozen P5 test requires `scorable` to accept such states. ACCEPT or CHANGE.
3. Each of the 14 new judgment calls: ACCEPT or CHANGE. In particular the gate's one-run claim scope and retry
   procedure (call 2), "an invalid OUT spends the first attempt" (call 4), and the fresh set left incomplete when an
   accepted game's records part is absent (call 5).
4. Whether the gate, as written, is ready to freeze and run once.

**Output:** `notes/decisions/advisor/round32_p2s1_code_review_sol_r2.md`; probes under
`notes/decisions/rust_port/round32/facts/p2s1_cr_sol2/`. One verdict line per stage. This is round 2 of at most 3.
