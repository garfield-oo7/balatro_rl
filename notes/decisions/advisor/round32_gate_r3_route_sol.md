# Sol ruling on the Round 32 replay gate fix route

## Q1. Use the existing registry hook in the test runner

Choose **(b)**. Give each scenario in the two named r2 tests a fresh scratch registry by patching `gate._claims_root()`. Share that registry across the initial run and retry or repair in the scenario. Apply the same setup to the wrong-capture and bound-absent scenarios in the r2 G6c test. Keep every assertion. [Round 2 retry test](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage1_r2.py:849) [Round 2 invalid OUT test](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage1_r2.py:951)

For the four named probes **and** `copied_out_with_rebased_receipt_path`, have a test-only runner import the unchanged `probe.py` and invoke each function inside its own fresh `patch.object(probe.gate, "_claims_root", ...)` context. Each copy probe must share its registry across the source and destination OUTs. Each retry or repair probe must share its registry across both attempts. Run the other named probes through the existing entry as applicable. Laziness Protocol favors using the existing test hook over adding an environment override to the production gate. [Claim root](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:974) [Copy probes](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s1_cr_sol3/probe.py:205)

Freeze-row wording:

> Reran the original Sol r3 probe functions with the probe source and assertions unchanged. The test runner supplied a fresh scratch claim registry per claim-bearing probe it invoked in process. All runs within each such probe shared that registry. The two r2 tests used the same scenario-level isolation.

## Q2. Keep the cases that enforce the reviewed behavior

Choose **subset**. Keep all named Sol probes. For the additional cases listed in the brief, keep:

- **G1, Check 2 float helpers.** Keep the strict integer domain for the archived action type and trade IDs. Check 2 compares the resolved trade actions. An integral float can pass Python's existing action-type equality, and the earlier review already applied full helper-shape validation to both checks. [Archive helper comparison](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:274) [Round 2 G1](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/advisor/round32_p2s1_code_review_sol_r2.md:23)
- **G2, `ambiguous`.** Keep this status for duplicate decision rows at the full capture point. It is an existing verdict diagnostic for duplicate decision evidence and keeps the comparison incomplete under A3. [Decision binding](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py:366) [A3 item 3](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A3.md:72)
- **G5, deleted, replaced, and imported-before caches.** Keep all three. Each can expose a gate that trusts files on disk after stale code has loaded. Verified source loading and refusal are both acceptable outcomes. The imported-before case leaves the stale cache in place until after the gate import. [Subprocess driver and test](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage1_r3.py:426)
- **G6c, capture path as a file and empty ledger beside a missing capture directory.** Keep both. Each must refuse before spending an attempt, and the first attempt must run after the directory is created. [Capture directory test](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage1_r3.py:713)

Exclude the two G4 members labeled `firings fails, qualifying game` and `values fails, qualifying game` from mandatory acceptance as written. They inject a field-level flag and require incompleteness for the apparently qualifying game in every case. G4 instead turns on which selection facts the receipt puts in doubt and what other bound evidence establishes. For example, a disputed pair can leave qualification established by another verified eligible pair. Also, `values` covers ante and board, while the synthetic `values` flag describes a pair buy-key mismatch, which belongs to `firings`. Keep the named receipt-failure probe, which leaves the suspect game's qualification unresolved. Test Behavior, Not Implementation favors checking the verdict against the facts that remain established. [G4 test members](/home/lostcase/.t3/worktrees/balatro_rl/round32/tests/test_round32_p2_stage1_r3.py:345) [Coverage field ownership](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_check.py:300) [Round 3 G4](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/advisor/round32_p2s1_code_review_sol_r3.md:11)

Q1: b
Q2: subset
