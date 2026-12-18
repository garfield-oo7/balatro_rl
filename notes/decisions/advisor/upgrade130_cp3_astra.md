# [Checkpoint 3 review of the No-AO baseline at `0c53d100`](/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/advisor/upgrade130_cp3_astra.md)

## Blockers

**Before launch, match execution to each night's approval.** The job lists in `night_plan.md` differ, but the supervisor receives only a date and optional opening time. It always runs a missing or stale smoke, starts fresh if no checkpoint verifies, and evaluates whenever three finals verify (`supervisor_v3noao.sh` lines 69–99 and 127–145). Dry run 12 confirms the stale smoke reruns. On night 2 this can replace an approved resume with a fresh 30M run, consume the night and leave no result. Check all unfinished copies for a usable bundle before installing night 2. Report any Traceback then, since it blocks the copy across nights. List conditional jobs explicitly in each approval or disable them for that night.

**Before recording, enforce panel validity.** The first post-run instruction exports rows. `v3_eval.py` lines 536–538 count masked actions, dead ends and truncations. A nonzero count can pass both the evaluator and `ao_check`, which checks joker ordering. The supervisor then runs curves, and `export_rows.py` writes the counts without refusing the panel. Require the three expected models, pinned identities, 1,000 V3_DEV deals each and zero violations before export. Run `ao_check` on each curve before reporting it too. Currently only the main panel gets that check before close-out.

**Before freezing, remove the AO cost claim.** Judgment under Explain the Number. The draft correctly identifies the simultaneous changes in AO, engine, scoring route and training runs. None of the observed gap can be attributed uniquely to AO. A2's own readout shows why “under 3 points means no measurable cost” fails. A2 beat A by 2.0 points, with a deal-clustered 95% interval of +0.2 to +3.9 for those models and a training-seed interval of −2.6 to +6.6. The historical 2.2–2.5 point standard error came from earlier recipes. Report the signed gap, three paired training-seed differences and a deal-clustered interval. Label pooled Wilson intervals descriptive. Use 3 points only as a practical threshold if desired.

## What checked out

**Prove It Works.** I parsed all three recipes with the trainer and compared them with A2's actual launch manifests after applying `honest_menu=True`. Only the run name, AO1 removal, stop-time removal and 500k to 15M retention changed. A2's recoveries used 10:10 after the approved extension. All three A2 15,040,512-step zips and finals matched their ledgers. The smoke arguments parse to 65,536 steps and arm V3. The resume argument check passed against a constructed launch manifest.

The tracked-file APFS copy, detached Git head, separate environment, fresh jackdaw clone and editable build look sound. Keep A2 copy 1's final and manifest available. Prelaunch tests read them through `tests/unit6_support.py` and `test_v3_eval.driver_copy`. They supply test inputs only. The recorded wrong-environment check failed as intended. Prelaunch checks the wheel, module location, clean sources, engine commit, digest and golden hash. Resume rejects changed digest or engine commit. Module hashes across recoveries are recorded, intentionally allowed to differ. The native evaluator checks stream completeness and self-check mismatches before the smoke reads the summary.

## Lesser issues

- The 43 recorded dry checks cover normal recovery, a cut save, smoke failure and the evaluation sequence. A2 actually finished in one extended window after a guard stop. Its launch log B4–B9 provides no separate-night installation test.
- The supervisor owns the only deadline. With `KeepAlive=false`, `AbandonProcessGroup=true` and separate trainer process groups, losing it can leave training past 08:00. Give the guard an independent deadline. A guard stop currently sends TERM and exits without checking survivors. Smoke and evaluation escalate after five seconds, despite the documented five minutes.
- A torn evaluation checkpoint line requires a fresh output directory (`rust_shop_panel.py` lines 534–540). The supervisor promises automatic resume into the same directory. Preserve the failed output and document recovery. Check Gate A6 around 23:25. A 23:08 launch plus ten minutes and two minutes of sampling misses 23:15.
- Judgment. Keep fewer than 33 wins as A2's historical collapse floor, derived from half of v3.0's weakest 65. Accept the missing manifest first deals and verify each real copy's eight reset rows. Count distinct deals separately. A2's logs contain 351, 90 and 294 repeated deal IDs respectively, including resume rows.

Read-only review. No job copy, smoke, training or evaluation ran.
