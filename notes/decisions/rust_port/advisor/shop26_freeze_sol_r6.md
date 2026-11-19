DISAGREE

GPT-6.2-Sol, shop26 freeze council round 3 of 3. Reviewed `shop26-build` at `d2bcf2e26`. The smoke record chain and separate K outputs are fixed. One label handling defect can stop `gate` and `bank` on an executed trade whose label capture the preregistration excludes from coverage and fitting.

## Round-2 findings at this head

| Seat and item | Status | Evidence |
|---|---|---|
| Sol M1 / Fable M1. Smoke records | Closed | `extension --smoke` records false. O2 uses the production thresholds and records AO on the smoke sample. §10 follows that family and assigns AO2-family K coverage to the fixture tests. I exercised the smoke decision path in memory through the empty-partition tranche, gate and bank. [Readout dispatch][dispatch] [Prereg §10][smoke] |
| Sol M2. Bind decisions and check K evidence | Closed | Records bind canonical JSON digests by role and block. Extension lists check the initial scan. O2 checks both initial roles. K readouts check the scan and the AO2 replay when required or supplied. I exercised extension with reversed path order and refusal of a substituted initial scan. `k_cells` checks exact keys, each baseline prefix and K firing step, and the same-trade fields when both arms are supplied. Bank checks Kk alone. The synthetic tranche test rejects a missing firing. [Decision digests][digests] [Readout dispatch][dispatch] [K checks][kchecks] [Tranche test][tranche-test] |
| Sol M3 / Fable S2. Recorder and controls | Closed | Reconciliation checks fields, row counts, earliest eligible exit, stratum and held flag. A stray recorder row on an empty cell, an optional list opposite null, and a blank action chain were rejected in memory. Empty partitions still work with `-`. [Recorder and control checks][reconcile] |
| Sol M4. Trade label group | **Open in one case** | Valid groups are tied to the trade's step, path, order, sort IDs and legal rows. A partial group with every saved label flagged invalid still stops the readout. See Must-fix. [Trade labels][labels] |
| Sol M5 / Fable M2. One arm per out | Closed | The Stage B runner refuses a two-arm invocation before starting workers. I checked that refusal directly with a synthetic deal list. §8 and §10 require separate outs. [Runner guard][runner] [Prereg §8][prereg-runner] [Prereg §10][smoke] |
| Sol S1 / Fable earlier item 4 and S3. STOP and HOLD | Partial | `unsupported` survives creation of the K row and the tracker's copy. STOP reports causes, resale and the upper bound for the scripted contrast. HOLD names the floors. STOP still lacks the teaching caveat. [K firing][kfire] [K tracker][ktrack] [Gate report][gate] |
| Sol S2 / Fable earlier item 3 and S1, S5. Production bank and disk probe | Partial | §10 states that the smoke has no probe range. Coverage names failed rebuilds by deal and adds the exception when one raises. The independent replay test still hashes the fixture's `_bank` payload. The rebuild fixture calls the predicate on in-memory labels. The production fitting split, canonical ordering and gzip coverage path have no equivalent integration test. [Prereg §10][smoke] [Coverage][coverage] [Fixture tests][fixture] |
| Sol S3 / Fable earlier item 5 and S5. Schema, scorer and restart | Partial | The runner diagnoses a cut JSONL row and directs recovery into a new out. §5 gives new-out recovery for missing or bad side files. The Stage B scorer override guard refused `BALATRO_SCORE_RNG` in memory. Null and empty exit orders fail, and a whitespace-only exit order passed my check. `--worker-threads` remains outside the manifest. Arm streams on resume are checked for presence, while the event streams are checked for list type. Git's code check uses checked NUL-separated status. Its rename handling still guesses from each token, and dirty metadata comes from a second status call. [Resume][resume] [Runner guard][runner] [Rank order][rank] [Manifest][manifest] [Prereg §5][prereg-resume] |
| Sol S4 / Fable earlier item 2. Smoke timing and memory | Partial | §10 labels per-call times as estimates and requires a peak-memory projection before the scan. The scorer fixture and its command are still unnamed. `_load` serializes the entire canonical payload once, and parsed outs stay resident. The control loop still rescans event streams per deal. [Prereg §10][smoke] [Canonical digest][load] [Control loop][controls] |
| Sol S5. Stone and hidden logs | Closed | §3 lists `stone`. The hidden-copier branch logs the board and returns before the firing counter. [Prereg §3][statuses] [AO2 exit][hidden] |
| Fable S4. Records | Partial | Input hashes are compared and an existing record path is refused before the readout. The preregistration explicitly commits deal-list hashes. It does not give the same instruction for decision records. [Readout dispatch][dispatch] [Prereg §8][prereg-runner] |
| Fable earlier item 6 and S6. Output and usage | Closed | Checker diagnostics stay off JSON stdout. In-memory extension, O2, tranche, gate and bank each parsed as JSON. The usage text names the record flags and the single-arm rule. The separate raw-file digest read is gone. [Quiet checker][quiet] [Readout usage][usage] [Canonical digest][load] |
| Fable earlier item 1 and S7 / Sol earlier M1. Review head and freeze identity | Reviewed, freeze step pending | Both fix commits are in the reviewed head. The merge adds only a campaign log change relative to its first parent. Generate and commit the final expected identity after review and any code fix. The pinned final tests and smoke follow. [Prereg §8][prereg-runner] [Prereg §10][smoke] |

## Must-fix

- **Exclude explicitly invalid captures without aborting the readout.** The recorder can skip a masked label and mark the saved remainder invalid. §6 excludes such labels from fitting and coverage. In memory, a sale-funded trade with one saved sale label marked `pair_valid=0` and a matching summary count raised `SystemExit`. A matching zero-label capture also raised. Both `gate` and `bank` call this validator. In `trade_labels`, keep the side metadata, count and firing-step checks, then return zero labels for an empty capture or a group with all flags zero. Apply the full shape, order, sort-ID and legality checks to groups marked valid. Keep rejecting mixed flags. Add a case for the partial invalid group beside the partial valid refusal. [Readout shape check][shape] [Label recorder][capture] [Prereg §6][label-prereg] [Label test][label-test]

## Should-fix

- Exercise `bank` and `coverage` through actual gzip side files in the fixture tests. Cover fitting versus probe, canonical order, and a failed rebuild.
- Add the teaching caveat to STOP. The reported interval estimates the scripted trade's effect. Teaching has a separate, unmeasured effect.
- Strip whitespace when validating `exit_order`. Check resume arm-stream types. Pin worker threads and parse the rename pairs from a single checked Git status.
- Name the scorer fixture and command. Record the smoke's peak memory before starting the scan, with the canonical serialization and retained outputs included. Index control streams by deal if the scan makes the per-control walks costly.
- Commit the decision records and log their digests. Put cut-JSONL recovery beside the side-file recovery in §5.

## Verification limits

Four game-free tests passed on the pinned interpreter and cores with bytecode and pytest's cache provider disabled. The selection was `-k "readout or runner_stage or k_lists_one"` in [test_shop26.py][tests]. Additional synthetic checks used in-memory results and side records. These checks show the invalid-capture failure, without establishing that a pinned game produces such a capture. Disk I/O, real games, the final pinned suite, live resume, production memory and timing, and the smoke remain unverified here. I did not generate the expected identity.

[usage]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:13
[load]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:228
[controls]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:327
[kchecks]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:487
[labels]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:542
[shape]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:561
[coverage]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:596
[gate]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:674
[digests]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:708
[dispatch]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_readout.py:790
[quiet]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_check.py:49
[reconcile]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_check.py:116
[rank]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_check.py:378
[resume]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/rust_shop_panel.py:305
[runner]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/rust_shop_panel.py:690
[manifest]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/rust_shop_panel.py:810
[kfire]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/copier_trade_rule.py:361
[ktrack]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/copier_trade_rule.py:419
[capture]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_stage_b.py:221
[hidden]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/scripts/shop26_stage_b.py:318
[tests]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/tests/test_shop26.py
[fixture]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/tests/test_shop26.py:503
[tranche-test]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/tests/test_shop26.py:723
[label-test]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/tests/test_shop26.py:810
[statuses]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/notes/decisions/rust_port/shop26/stageB_prereg.md:135
[prereg-resume]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/notes/decisions/rust_port/shop26/stageB_prereg.md:222
[label-prereg]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/notes/decisions/rust_port/shop26/stageB_prereg.md:244
[prereg-runner]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/notes/decisions/rust_port/shop26/stageB_prereg.md:366
[smoke]: /home/lostcase/.t3/worktrees/balatro_rl/shop26-build-ae55b1d5de4e1720/notes/decisions/rust_port/shop26/stageB_prereg.md:482
