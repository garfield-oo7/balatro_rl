# Round 32 Phase 2 stage 1 code review, Sol round 2

The reconstruction map and the bare RR78 and AO adapter pass at `17178e0a1`. Hold the gate freeze. A missing pair row can shrink the fresh set and let the verdict pass. The gate can also run twice under one freeze, or accept a retry over a changed set of accepted games. [Round 2 brief](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/p2_stage1_review_brief_r2.md)

## Map and checker

**M1 closed.** First-action import binds the entity to the action's area, validates hand targets, and checks the resulting engine action. The selection fallback uses `Game.check` on a copy after matching the legal type and entity. It preserves untargeted uses and tests The Fool before checking a use that would need its private history. [Reconstruction map code](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_p2_map.py:465)

**M2 boundary ruling — ACCEPT.** A3 item 5 puts the firing-key join in the dispatcher or replay checker. The replay checker provides the joined facts for kind (a) exits and kind (b) points. The map validates counts, decision variants and trade-leg areas. Stage 2 must require that join for every in-scope kind (a) exit before dispatch, including exits for which calling `scorable` in isolation succeeds with null RR78 facts. G2 below still applies to the identity of the evidence behind the join. [A3 item 5](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/amendment_A3.md:109)

The map covers the frozen exact list and its post-Boss exception. It specifies the allowlist, card rebinding, legal-action check, paired draw and target streams, preview seed, defaults, and known approximations. The empty-pool draw order and the `round_bonus` domain now agree with the implementation. [Frozen map candidate](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/phase2_map.md)

## Adapter and AO

**R1–R3 closed.** The scoring preflight aborts before the estimator sees a Fortune Teller trial. Scoring keeps its held and acquisition guards, and the separate gate composition allows A5 trials. The only full-history switch on the scoring-side firing refuses reconstructed run seeds. The stage 2 worker still has to exclude the gate module and capture files. Count and decision validation run before stepping, and admissible recorded actions retain the frozen hard guards. The focused tests also exercised AO v1 ordering and Check 1 on the permitted full fixture snapshots. [Bare adapter](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_rr_bare.py:219)

## Gate findings

Every probe below fails at the reviewed implementation. The fixes are pre-freeze implementation work under the current text.

| Finding | Observed failure and required behavior |
|---|---|
| **G1. Compare the full resolved helper action.** `helper_target_tuple` | Add a hand-selection tuple to an archived SellCard. Check 1 and Check 2 both report equality. The type and entity are right, but the helper carries a selection impossible for the actual engine action. Require the correct target shape for each resolved helper before comparing. Reroll, SellCard and BuyCard carry no card-selection tuple. Wrapper table indices can remain diagnostic. |
| **G2. Resolve each full capture key uniquely.** `decision_artifact_uniqueness` | Duplicate the public and hidden entries under the same full decision key. The public schema accepts them and Check 2 compares equal via the positional reference. Require exactly one public and one hidden entry under the decision-row key, at the referenced index. Report duplicate keys as ambiguous. Apply this to fixed and fresh comparisons. |
| **G3. Join each records document to the acceptance key before applying exclusions.** `accepted_records_identity` | A non-excluded accepted game's receipt binds a records document that names a disclosed game. It disappears from the fresh population and the verdict passes with the other comparisons stubbed equal. A receipt proves which bytes were accepted. Bind the document's copy and deal to the accepted copy and deal before projecting and ranking records. A mismatched document for a non-excluded accepted game leaves the population incomplete. |
| **G4. Establish full selection evidence before declaring an evaluation nonqualifying.** `fresh_partial_pairs` | Drop the Fortune Teller pair row while leaving the writer's archived evaluation count intact. The evaluation vanishes from the fresh set, and the verdict passes with the other comparisons stubbed equal. Validate the pair identity and count evidence that can affect qualification before ranking, including for evaluations that now appear to have zero private buys. If the archive cannot establish whether an otherwise in-scope evaluation qualifies, record an incomplete population. Keep comparisons for the known members. |
| **G5. Run the code verified against the frozen commit.** `stale_dependency_bytecode` | Restore the exact source bytes after compiling an altered local checker into Python's unchecked-hash bytecode cache. The gate runs with that checker loaded and passes its implementation verification. Use a launch path that loads dependencies from the verified source placement with a fresh bytecode cache or equivalent verified imports. Checking source bytes after import leaves the loaded code unverified. |
| **G6a. The freeze owns the claim.** `duplicate_freeze_log` | Copy the same freeze row to a second log filename and supply another verdict path. Both calls reach the computation over the same capture. Give the registered production freeze a single persistent claim location that a caller cannot change by copying or renaming a log. Refuse alternate paths or resolve them to that claim. |
| **G6b. Retry follows an ended attempt over the same verified inputs.** `retry_while_running`, `retry_changed_inputs` | A matching retry row starts a second computation while attempt 1 is still inside `compute`. After an ended attempt, a changed accepted-game set also reaches the retry at the same capture path. Require exclusive ownership through computation and publication. Admit a retry only after attempt 1 has ended without a verdict. Bind and compare a digest of the verified acceptance input snapshot, including membership and receipt-bound parts, in addition to head, map, list and paths. |
| **G6c. Verify the OUT before spending the claim.** `invalid_out_claim` | A corrupt acceptance receipt spends attempt 1 before the gate can identify its inputs. Verify the requested OUT before spending the one execution and bind that verified input receipt to the attempt. A valid receipt with a bound-absent part remains admissible input with an incomplete comparison or population. |

The selection gap in G4 is independent of whether an individual selected member can pass Check 2. That check cannot see a member already dropped by the selector. The Phase 1 acceptance reader verifies receipt bytes, while its coverage checker can record incomplete evidence for an accepted game. The fix can use verified coverage evidence where it establishes the selection facts, or validate the facts independently against the archive. [Gate implementation](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_replay_gate.py) [Acceptance reader](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_check.py:1029) [Coverage checker](/home/lostcase/.t3/worktrees/balatro_rl/round32/scripts/round32_check.py:240)

## Rulings on the 14 new calls

The numbering follows the build report. Its calls 7, 8 and 11 address the OUT timing, missing records and claim scope highlighted in the review brief. [Build report](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/p2_stage1_build_report.md:403)

| Call | Ruling |
|---|---|
| 1. M1 errors | **ACCEPT.** Structural failures and engine refusals both become reconstruction gaps at the checker. |
| 2. M2 count by kind | **ACCEPT.** Count 0 at kind (a), 1–5 at kind (b), and no RR78 facts at kind (c). The dispatcher owns when a kind (a) descriptor needs facts. |
| 3. Shared RR78 decision domain | **ACCEPT.** The map and firing use the same decision validation. |
| 4. Abort the first forbidden trial | **ACCEPT.** The refusal is available outside R's per-pair exception handler. |
| 5. Explicit `recorded_plan` guard | **ACCEPT.** The planner steps nothing. Each production entry point supplies its own guard tuple. |
| 6. Row and helper step binding | **ACCEPT.** The writer establishes row step `firing step + k`. The gate compares helper order and resolved actions. It can keep helper step numbers as metadata. Require the full resolved action shape under G1. |
| 7. Invalid OUT spends attempt 1 | **CHANGE.** Verify the OUT before claiming. Preserve the distinction between an invalid OUT and a valid receipt with bound-absent evidence. G6c. |
| 8. Bound-absent records | **ACCEPT.** A non-excluded accepted game with absent or unreadable records leaves the population incomplete. |
| 9. Compare the known fresh members | **ACCEPT.** Keep their comparisons and the population gap in the same binding verdict. |
| 10. Repository provenance scope | **ACCEPT.** Repository provenance and the existing interpreter and jackdaw environment pins can stay separate. Fix the repository import verification under G5. |
| 11. Claim scope and retry | **CHANGE.** Keep an exclusive, persistent claim and one retry. Bind it to the registered freeze and verified input snapshot, and wait for the first attempt to end. G6a and G6b. |
| 12. Final rename | **ACCEPT.** One final rename works under exclusive gate ownership of the verdict path through publication. G6 must establish that ownership across all authorized invocations. |
| 13. Kind (a) visit binding | **ACCEPT.** The writer uses the same visit ordinal for the decision row and firing. |
| 14. Development probes | **ACCEPT.** The new calls preserve the development-only comparison route. The earlier full outputs retain their original provenance. |

## Earlier calls revisited

- **ACCEPT** 1–16, with the round 1 changes now applied to 5, 10, 12, 13 and 16. This includes the map's exact list, voucher refusal, target and preview construction, canonical ordering, checker reasons, history guards and AO scope.
- **ACCEPT** 17–20 as design choices. The archived action goes to the checker as descriptor evidence and stays out of the estimator. Keep the checker before the firing, derive the expected evaluations from the pinned list, and keep the separate incomplete and mismatch statuses. G1 and G2 govern the evidence those choices use.
- **CHANGE** 21. Acceptance-bound reads replace folder discovery. Also require the document-to-receipt identity join under G3.
- **ACCEPT** 22 and 23. Keep A5 diagnostics and the extra Check 1 stop and refusal comparisons, with G1's complete action validation.
- **CHANGE** 24. Keep selection before comparisons. Detect unknown qualification evidence under G4 and verify the OUT before claiming under G6c.
- **ACCEPT** 25. An import failure makes the state unscorable as a reconstruction gap.

No amendment is needed for the required fixes. **AMENDMENT NEEDED** if an alternate fresh frame would drop games whose eligibility cannot be established. A5 defines the population by accepted games, and the frozen text gives no such exclusion.

## Verification

I reviewed `17178e0a1` and verified the worktree's scripts, tests and map matched that revision. The newer worktree commits contained review and campaign material. I ran the Stage 1 acceptance suite, the round 1 regression suite, and the map vector tests. All 59 passed. Nine new regression probes reproduced the issues above. The gate probes used synthetic receipts and states. I did not open Phase 1 production data, reconstruct any Phase 1 state, or compute a Phase 2 score or effect. The only saved smoke fixture use was the permitted full-snapshot adapter check. [Probe script](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s1_cr_sol2/probe.py) [Probe output](/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/p2s1_cr_sol2/probe.out)

Build the Lever and Prove It Works led to rerunnable probes for each finding. Test Behavior, Not Implementation kept the checks on equality, population completeness, loaded code, and whether a second invocation entered computation.

Map and checker — PASS  
Adapter and AO — PASS  
Gate script — FIX

